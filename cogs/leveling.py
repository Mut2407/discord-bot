import time
import random
from typing import Union
import discord
from discord.ext import commands, tasks
from database import load_data, save_data, get_user_data, get_guild_data

XP_COOLDOWN = 10  # 10 giây giữa mỗi lần nhận XP khi chat


class LevelChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, panel_view: "LevelConfigView"):
        self.panel_view = panel_view
        super().__init__(
            placeholder="📺 Chọn kênh cố định gửi thông báo lên cấp...",
            channel_types=[discord.ChannelType.text, discord.ChannelType.news],
            min_values=1,
            max_values=1,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        selected_channel = self.values[0]
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)

        guild_data["level_channel"] = selected_channel.id
        guild_data.setdefault("level_up_enabled", True)
        save_data(data)

        embed = self.panel_view.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class LevelConfigView(discord.ui.View):
    def __init__(self, cog: "Leveling", guild: discord.Guild, author_id: int):
        super().__init__(timeout=180)
        self.cog = cog
        self.author_id = author_id
        self.message: discord.Message = None
        self.add_item(LevelChannelSelect(self))
        self.sync_state(guild)

    def sync_state(self, guild: discord.Guild) -> discord.Embed:
        data = load_data()
        guild_data = get_guild_data(data, guild.id)

        is_enabled = guild_data.get("level_up_enabled", True)
        if is_enabled:
            self.toggle_btn.label = "🟢 Thông báo: BẬT"
            self.toggle_btn.style = discord.ButtonStyle.success
        else:
            self.toggle_btn.label = "🔴 Thông báo: TẮT"
            self.toggle_btn.style = discord.ButtonStyle.danger

        channel_id = guild_data.get("level_channel")
        channel = guild.get_channel(channel_id) if channel_id else None

        if is_enabled:
            location = channel.mention if channel else "**Kênh thành viên đang tương tác** (Mặc định)"
            status_text = f"🟢 **Đang bật** — Gửi tại {location}"
        else:
            saved_location = channel.mention if channel else "Kênh thành viên đang tương tác"
            status_text = (
                f"🔴 **Đang tắt** (Vẫn tính XP & tăng Level ngầm)\n"
                f"📌 Chế độ kênh đã lưu: {saved_location}"
            )

        embed = discord.Embed(
            title="⚙️ Bảng cấu hình thông báo Level Up",
            description="Chọn kênh cố định ở menu bên dưới hoặc dùng các nút để bật/tắt thông báo thăng cấp.",
            color=discord.Color.gold(),
        )
        embed.add_field(name="📡 Trạng thái & Kênh thông báo", value=status_text, inline=False)
        embed.set_footer(text="Bảng điều khiển tự khóa sau 3 phút không thao tác.")
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id and not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                "❌ Chỉ người mở bảng cài đặt hoặc quản trị viên mới có thể thao tác.",
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="🟢 Thông báo: BẬT", style=discord.ButtonStyle.success, row=1)
    async def toggle_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        current = guild_data.get("level_up_enabled", True)
        guild_data["level_up_enabled"] = not current
        save_data(data)

        embed = self.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="📍 Kênh đang chat", style=discord.ButtonStyle.primary, row=1)
    async def fallback_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        guild_data["level_channel"] = None
        save_data(data)

        embed = self.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="📨 Gửi thử", style=discord.ButtonStyle.secondary, row=1)
    async def test_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        user_data = get_user_data(data, interaction.user.id)

        channel_id = guild_data.get("level_channel")
        target_channel = interaction.guild.get_channel(channel_id) if channel_id else interaction.channel
        current_lvl = user_data["level"]

        await self.cog.send_level_up_embed(
            interaction.guild,
            interaction.user,
            current_lvl,
            current_lvl + 1,
            target_channel,
        )
        await interaction.response.send_message(
            f"✅ Đã gửi bản xem trước thông báo lên cấp sang {target_channel.mention}!",
            ephemeral=True,
        )


class Leveling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.xp_cooldowns = {}

    async def cog_load(self):
        if not self.voice_xp_loop.is_running():
            self.voice_xp_loop.start()

    def cog_unload(self):
        self.voice_xp_loop.cancel()

    async def send_level_up_embed(self, guild, member, old_level: int, new_level: int, target_channel):
        if not target_channel:
            return

        next_xp = new_level * 100
        embed = discord.Embed(
            title="🎉 CHÚC MỪNG THĂNG CẤP!",
            description=f"Xin chúc mừng {member.mention} đã đạt cột mốc cấp độ mới!",
            color=discord.Color.gold()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(
            name="📈 Cấp độ",
            value=f"`Level {old_level}` ➔ **`Level {new_level}`**",
            inline=True
        )
        embed.add_field(
            name="✨ Mục tiêu kế tiếp",
            value=f"**{next_xp:,} XP**",
            inline=True
        )
        embed.set_footer(
            text=f"{guild.name} • Trò chuyện hoặc treo voice để nhận thêm XP!",
            icon_url=guild.icon.url if guild.icon else None
        )

        try:
            await target_channel.send(content=member.mention, embed=embed)
        except discord.Forbidden:
            pass

    async def add_xp(self, guild, member, xp_gain, fallback_channel=None):
        data = load_data()
        user_data = get_user_data(data, member.id)

        old_level = user_data["level"]
        user_data["xp"] += xp_gain

        leveled_up = False
        while user_data["xp"] >= user_data["level"] * 100:
            user_data["xp"] -= user_data["level"] * 100
            user_data["level"] += 1
            leveled_up = True

        new_level = user_data["level"]
        guild_data = get_guild_data(data, guild.id)
        level_channel_id = guild_data.get("level_channel")
        level_up_enabled = guild_data.get("level_up_enabled", True)
        save_data(data)

        if leveled_up and level_up_enabled:
            target_channel = (
                guild.get_channel(level_channel_id)
                if level_channel_id else None
            )
            if target_channel is None:
                target_channel = fallback_channel

            await self.send_level_up_embed(guild, member, old_level, new_level, target_channel)

    @tasks.loop(minutes=1)
    async def voice_xp_loop(self):
        for guild in self.bot.guilds:
            for channel in guild.voice_channels:
                if guild.afk_channel and channel.id == guild.afk_channel.id:
                    continue

                for member in channel.members:
                    if member.bot:
                        continue
                    if member.voice and (member.voice.self_deaf or member.voice.deaf):
                        continue

                    xp_gain = random.randint(10, 15)
                    await self.add_xp(guild, member, xp_gain, fallback_channel=channel)

    @voice_xp_loop.before_loop
    async def before_voice_xp_loop(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot:
            return

        if message.guild and not message.content.startswith('!'):
            now = time.time()
            last_time = self.xp_cooldowns.get(message.author.id, 0)

            if now - last_time >= XP_COOLDOWN:
                self.xp_cooldowns[message.author.id] = now
                xp_gain = random.randint(15, 25)
                await self.add_xp(message.guild, message.author, xp_gain, fallback_channel=message.channel)

    @commands.command(name='setlevel')
    @commands.has_permissions(manage_guild=True)
    async def setlevel(self, ctx, target: Union[discord.TextChannel, str] = None):
        if target is None:
            view = LevelConfigView(self, ctx.guild, ctx.author.id)
            embed = view.sync_state(ctx.guild)
            view.message = await ctx.send(embed=embed, view=view)
            return

        data = load_data()
        guild_data = get_guild_data(data, ctx.guild.id)

        if isinstance(target, discord.TextChannel):
            guild_data["level_channel"] = target.id
            guild_data["level_up_enabled"] = True
            save_data(data)
            embed = discord.Embed(
                title="✅ Đã cài đặt kênh thông báo Level",
                description=f"Thông báo lên cấp đã được bật và sẽ gửi tại {target.mention}.",
                color=discord.Color.green()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["on", "bat"]:
            guild_data["level_up_enabled"] = True
            save_data(data)
            await ctx.send("🟢 Đã **bật** thông báo lên cấp!")
        elif isinstance(target, str) and target.lower() in ["off", "tat"]:
            guild_data["level_up_enabled"] = False
            save_data(data)
            embed = discord.Embed(
                title="🔴 Đã tắt thông báo Level Up",
                description="Bot sẽ không gửi tin nhắn chúc mừng khi lên cấp (vẫn cộng XP và tăng Level bình thường).",
                color=discord.Color.red()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["reset", "none", "default"]:
            guild_data["level_channel"] = None
            save_data(data)
            embed = discord.Embed(
                title="🔄 Đã đặt lại kênh thông báo Level",
                description="Bot sẽ thông báo lên cấp trực tiếp tại kênh thành viên đang tương tác.",
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() == "test":
            user_data = get_user_data(data, ctx.author.id)
            channel_id = guild_data.get("level_channel")
            target_channel = ctx.guild.get_channel(channel_id) if channel_id else ctx.channel
            await self.send_level_up_embed(
                ctx.guild,
                ctx.author,
                user_data["level"],
                user_data["level"] + 1,
                target_channel,
            )
        else:
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy gõ `!setlevel` để mở bảng cấu hình.")

    @setlevel.error
    async def setlevel_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")

    @commands.command(name='rank')
    async def rank(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        if target.bot:
            await ctx.send("❌ Bot không tham gia hệ thống tính cấp độ.")
            return

        data = load_data()
        user_data = get_user_data(data, target.id)
        save_data(data)

        level = user_data["level"]
        xp = user_data["xp"]
        xp_needed = level * 100

        member_scores = []
        for m in ctx.guild.members:
            if not m.bot:
                u = get_user_data(data, m.id)
                member_scores.append((m.id, u["level"], u["xp"]))
        member_scores.sort(key=lambda x: (x[1], x[2]), reverse=True)

        rank_pos = next((idx + 1 for idx, item in enumerate(member_scores) if item[0] == target.id), 1)

        filled = int((xp / xp_needed) * 10) if xp_needed > 0 else 0
        filled = max(0, min(10, filled))
        progress_bar = "🟩" * filled + "⬜" * (10 - filled)

        embed = discord.Embed(
            title=f"📊 Thông tin cấp độ — {target.display_name}",
            color=discord.Color.purple()
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="🏅 Thứ hạng", value=f"**#{rank_pos}**", inline=True)
        embed.add_field(name="⭐ Cấp độ", value=f"**Level {level}**", inline=True)
        embed.add_field(name="✨ Kinh nghiệm", value=f"**{xp} / {xp_needed} XP**", inline=True)
        embed.add_field(name="Tiến trình lên cấp", value=progress_bar, inline=False)

        await ctx.send(embed=embed)

    @rank.error
    async def rank_error(self, ctx, error):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("⚠️ Không tìm thấy thành viên này! Hãy dùng `!rank` hoặc `!rank @user`.")

    @commands.command(name='leaderboard', aliases=['lb', 'top'])
    async def leaderboard(self, ctx):
        data = load_data()
        guild_ranking = []

        for m in ctx.guild.members:
            if not m.bot:
                u = get_user_data(data, m.id)
                guild_ranking.append((m, u["level"], u["xp"]))

        guild_ranking.sort(key=lambda x: (x[1], x[2]), reverse=True)
        top_10 = guild_ranking[:10]

        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for idx, (member, lvl, xp) in enumerate(top_10):
            prefix = medals[idx] if idx < 3 else f"**#{idx + 1}**"
            lines.append(f"{prefix} {member.mention} — **Level {lvl}** (`{xp}/{lvl * 100} XP`)")

        embed = discord.Embed(
            title=f"🏆 Bảng xếp hạng — {ctx.guild.name}",
            description="\n".join(lines) if lines else "Chưa có dữ liệu xếp hạng.",
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Leveling(bot))