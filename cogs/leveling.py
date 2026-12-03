import time
import random
from typing import Union
import discord
from discord.ext import commands, tasks
from database import load_data, save_data, get_user_data, get_guild_data

XP_COOLDOWN = 10  # 10 giây giữa mỗi lần nhận XP khi chat


class Leveling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.xp_cooldowns = {}

    async def cog_load(self):
        if not self.voice_xp_loop.is_running():
            self.voice_xp_loop.start()

    def cog_unload(self):
        self.voice_xp_loop.cancel()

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
        save_data(data)

        if leveled_up:
            target_channel = (
                guild.get_channel(level_channel_id)
                if level_channel_id else None
            )
            if target_channel is None:
                target_channel = fallback_channel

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

            if target_channel:
                try:
                    await target_channel.send(content=member.mention, embed=embed)
                except discord.Forbidden:
                    pass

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
    async def setlevel(self, ctx, target: Union[discord.TextChannel, str]):
        data = load_data()
        guild_data = get_guild_data(data, ctx.guild.id)

        if isinstance(target, discord.TextChannel):
            guild_data["level_channel"] = target.id
            save_data(data)
            embed = discord.Embed(
                title="✅ Đã cài đặt kênh thông báo Level",
                description=f"Tất cả thông báo lên cấp sẽ được gửi tại {target.mention}.",
                color=discord.Color.green()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["off", "reset", "none", "tat"]:
            guild_data["level_channel"] = None
            save_data(data)
            embed = discord.Embed(
                title="🔄 Đã đặt lại kênh thông báo Level",
                description="Bot sẽ thông báo lên cấp trực tiếp tại kênh thành viên đang tương tác.",
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)
        else:
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập `!setlevel #kênh` hoặc `!setlevel off`.")

    @setlevel.error
    async def setlevel_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setlevel #level-up`")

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