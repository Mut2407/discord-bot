import re
from typing import Union
import discord
from discord.ext import commands
from database import load_data, save_data, get_guild_data

DEFAULTS = {
    "welcome": {
        "content": "Chào mừng {user} đến với server! 🎉",
        "title": "👋 CHÀO MỪNG THÀNH VIÊN MỚI!",
        "description": (
            "Chào mừng {user} đã gia nhập **{server}**!\n"
            "Chúc bạn có những phút giây trò chuyện vui vẻ cùng mọi người."
        ),
        "color": discord.Color.purple(),
        "label": "Chào mừng",
    },
    "goodbye": {
        "content": "",
        "title": "🚪 TẠM BIỆT THÀNH VIÊN",
        "description": (
            "**{username}** (`{tag}`) vừa rời khỏi **{server}**.\n"
            "Hẹn gặp lại bạn vào một ngày không xa!"
        ),
        "color": discord.Color.red(),
        "label": "Tạm biệt",
    },
}


def format_template(text: str, member: discord.Member) -> str:
    if not text:
        return ""
    guild = member.guild
    replacements = {
        "{user}": member.mention,
        "{username}": member.display_name,
        "{tag}": member.name,
        "{server}": guild.name,
        "{member_count}": str(guild.member_count),
    }
    for key, value in replacements.items():
        text = text.replace(key, value)

    def replace_channel(match: re.Match) -> str:
        channel_name = match.group(1)
        channel = discord.utils.get(guild.channels, name=channel_name)
        return channel.mention if channel else match.group(0)

    text = re.sub(r"(?<!<)#([^\s#<>]+)", replace_channel, text)
    return text


class ChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, panel_view: "ConfigPanelView"):
        self.panel_view = panel_view
        super().__init__(
            placeholder="📺 Chọn kênh gửi thông báo...",
            channel_types=[discord.ChannelType.text, discord.ChannelType.news],
            min_values=1,
            max_values=1,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        selected_channel = self.values[0]
        mode = self.panel_view.mode
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)

        guild_data[f"{mode}_channel"] = selected_channel.id
        guild_data.setdefault(f"{mode}_enabled", True)
        save_data(data)

        embed = self.panel_view.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class ContentModal(discord.ui.Modal):
    def __init__(self, panel_view: "ConfigPanelView", guild_data: dict):
        self.panel_view = panel_view
        mode = panel_view.mode
        defaults = DEFAULTS[mode]

        super().__init__(title=f"Cấu hình nội dung {defaults['label']}")

        raw_content = guild_data.get(f"{mode}_content")
        current_content = defaults["content"] if raw_content is None else raw_content
        current_title = guild_data.get(f"{mode}_title") or defaults["title"]
        current_desc = guild_data.get(f"{mode}_description") or defaults["description"]

        self.msg_content = discord.ui.TextInput(
            label="Tin nhắn ngoài khung (bỏ trống nếu không cần)",
            style=discord.TextStyle.short,
            required=False,
            max_length=200,
            default=current_content,
            placeholder="VD: Chào mừng {user} đến với server! 🎉",
        )
        self.embed_title = discord.ui.TextInput(
            label="Tiêu đề khung (Title)",
            style=discord.TextStyle.short,
            required=True,
            max_length=100,
            default=current_title,
            placeholder="VD: 👋 CHÀO MỪNG THÀNH VIÊN MỚI!",
        )
        self.embed_desc = discord.ui.TextInput(
            label="Nội dung chính (Description)",
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1000,
            default=current_desc,
            placeholder="Biến hỗ trợ: {user}, {username}, {tag}, {server}, {member_count}",
        )

        self.add_item(self.msg_content)
        self.add_item(self.embed_title)
        self.add_item(self.embed_desc)

    async def on_submit(self, interaction: discord.Interaction):
        mode = self.panel_view.mode
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)

        guild_data[f"{mode}_content"] = self.msg_content.value.strip()
        guild_data[f"{mode}_title"] = self.embed_title.value.strip()
        guild_data[f"{mode}_description"] = self.embed_desc.value.strip()
        save_data(data)

        embed = self.panel_view.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self.panel_view)


class ConfigPanelView(discord.ui.View):
    def __init__(self, cog: "Welcome", guild: discord.Guild, author_id: int, mode: str):
        super().__init__(timeout=180)
        self.cog = cog
        self.author_id = author_id
        self.mode = mode  # "welcome" hoặc "goodbye"
        self.message: discord.Message = None
        self.add_item(ChannelSelect(self))
        self.sync_state(guild)

    def sync_state(self, guild: discord.Guild) -> discord.Embed:
        data = load_data()
        guild_data = get_guild_data(data, guild.id)
        defaults = DEFAULTS[self.mode]

        is_enabled = guild_data.get(f"{self.mode}_enabled", True)
        if is_enabled:
            self.toggle_btn.label = "🟢 Thông báo: BẬT"
            self.toggle_btn.style = discord.ButtonStyle.success
        else:
            self.toggle_btn.label = "🔴 Thông báo: TẮT"
            self.toggle_btn.style = discord.ButtonStyle.danger

        channel_id = guild_data.get(f"{self.mode}_channel")
        channel = guild.get_channel(channel_id) if channel_id else None

        if is_enabled and channel:
            channel_status = f"🟢 **Đang bật** — Gửi tại {channel.mention}"
        elif is_enabled and not channel:
            channel_status = "🟡 **Đang bật** — Chưa chọn kênh gửi"
        else:
            saved_note = f" (Kênh đã lưu: {channel.mention})" if channel else ""
            channel_status = f"🔴 **Đang tắt**{saved_note}"

        raw_content = guild_data.get(f"{self.mode}_content")
        current_content = defaults["content"] if raw_content is None else raw_content
        current_title = guild_data.get(f"{self.mode}_title") or defaults["title"]
        current_desc = guild_data.get(f"{self.mode}_description") or defaults["description"]

        embed = discord.Embed(
            title=f"⚙️ Bảng cấu hình {defaults['label']}",
            description="Chọn kênh ở menu bên dưới hoặc bấm các nút chức năng để tùy chỉnh.",
            color=defaults["color"],
        )
        embed.add_field(name="📡 Trạng thái & Kênh", value=channel_status, inline=False)
        embed.add_field(
            name="💬 Tin nhắn ngoài khung",
            value=f"`{current_content}`" if current_content else "*Không có*",
            inline=False,
        )
        embed.add_field(name="🏷️ Tiêu đề khung", value=current_title, inline=False)
        embed.add_field(name="📝 Nội dung chính", value=current_desc, inline=False)
        embed.add_field(
            name="🧩 Biến tự động hỗ trợ",
            value="`{user}` Tag thành viên • `{username}` Tên hiển thị • `{tag}` Tên gốc • `{server}` Tên server • `{member_count}` Tổng thành viên • `#tên-kênh`",
            inline=False,
        )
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
        current = guild_data.get(f"{self.mode}_enabled", True)
        guild_data[f"{self.mode}_enabled"] = not current
        save_data(data)

        embed = self.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="✏️ Sửa nội dung", style=discord.ButtonStyle.primary, row=1)
    async def edit_content_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        await interaction.response.send_modal(ContentModal(self, guild_data))

    @discord.ui.button(label="📨 Gửi thử", style=discord.ButtonStyle.secondary, row=1)
    async def test_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        channel_id = guild_data.get(f"{self.mode}_channel")
        target_channel = interaction.guild.get_channel(channel_id) if channel_id else interaction.channel

        await self.cog.send_custom_embed(target_channel, interaction.user, self.mode)
        await interaction.response.send_message(
            f"✅ Đã gửi bản xem trước sang {target_channel.mention}!",
            ephemeral=True,
        )

    @discord.ui.button(label="🔄 Mặc định", style=discord.ButtonStyle.secondary, row=1)
    async def reset_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = load_data()
        guild_data = get_guild_data(data, interaction.guild.id)
        guild_data[f"{self.mode}_content"] = None
        guild_data[f"{self.mode}_title"] = None
        guild_data[f"{self.mode}_description"] = None
        save_data(data)

        embed = self.sync_state(interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self)


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def send_custom_embed(self, channel: discord.TextChannel, member: discord.Member, mode: str):
        guild = member.guild
        data = load_data()
        guild_data = get_guild_data(data, guild.id)
        defaults = DEFAULTS[mode]

        raw_content = guild_data.get(f"{mode}_content")
        raw_content = defaults["content"] if raw_content is None else raw_content
        raw_title = guild_data.get(f"{mode}_title") or defaults["title"]
        raw_desc = guild_data.get(f"{mode}_description") or defaults["description"]

        content_text = format_template(raw_content, member)
        title_text = format_template(raw_title, member)
        desc_text = format_template(raw_desc, member)

        embed = discord.Embed(
            title=title_text,
            description=desc_text,
            color=defaults["color"],
        )
        embed.set_thumbnail(url=member.display_avatar.url)

        if mode == "welcome":
            embed.add_field(
                name="👤 Thành viên",
                value=f"**{member.display_name}** (`{member.name}`)",
                inline=True,
            )
            embed.add_field(
                name="👥 Tổng số thành viên",
                value=f"**#{guild.member_count}**",
                inline=True,
            )
        else:
            embed.add_field(
                name="👥 Thành viên còn lại",
                value=f"**{guild.member_count}** thành viên",
                inline=True,
            )

        embed.set_footer(
            text=f"ID: {member.id}",
            icon_url=guild.icon.url if guild.icon else None,
        )

        try:
            await channel.send(content=content_text if content_text else None, embed=embed)
        except discord.Forbidden:
            pass

    @commands.Cog.listener()
    async def on_member_join(self, member):
        if member.bot:
            return
        data = load_data()
        guild_data = get_guild_data(data, member.guild.id)
        if not guild_data.get("welcome_enabled", True):
            return
        channel_id = guild_data.get("welcome_channel")
        if channel_id:
            channel = member.guild.get_channel(channel_id)
            if channel:
                await self.send_custom_embed(channel, member, "welcome")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        if member.bot:
            return
        data = load_data()
        guild_data = get_guild_data(data, member.guild.id)
        if not guild_data.get("goodbye_enabled", True):
            return
        channel_id = guild_data.get("goodbye_channel")
        if channel_id:
            channel = member.guild.get_channel(channel_id)
            if channel:
                await self.send_custom_embed(channel, member, "goodbye")

    async def _handle_setup_command(self, ctx, mode: str, target: Union[discord.TextChannel, str] = None):
        if target is None:
            view = ConfigPanelView(self, ctx.guild, ctx.author.id, mode)
            embed = view.sync_state(ctx.guild)
            view.message = await ctx.send(embed=embed, view=view)
            return

        data = load_data()
        guild_data = get_guild_data(data, ctx.guild.id)
        label = DEFAULTS[mode]["label"]

        if isinstance(target, discord.TextChannel):
            guild_data[f"{mode}_channel"] = target.id
            guild_data[f"{mode}_enabled"] = True
            save_data(data)
            embed = discord.Embed(
                title=f"✅ Đã cài đặt kênh {label}",
                description=f"Thông báo đã được bật và sẽ gửi tại {target.mention}.\nGõ `!set{mode}` để mở bảng điều khiển.",
                color=discord.Color.green(),
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["on", "bat"]:
            guild_data[f"{mode}_enabled"] = True
            save_data(data)
            await ctx.send(f"🟢 Đã **bật** thông báo {label}!")
        elif isinstance(target, str) and target.lower() in ["off", "reset", "none", "tat"]:
            guild_data[f"{mode}_enabled"] = False
            save_data(data)
            embed = discord.Embed(
                title=f"🔴 Đã tắt thông báo {label}",
                description=f"Bot sẽ tạm ngừng gửi thông báo {label.lower()} (vẫn giữ nguyên kênh và nội dung đã cài).",
                color=discord.Color.red(),
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() == "test":
            channel_id = guild_data.get(f"{mode}_channel")
            channel = ctx.guild.get_channel(channel_id) if channel_id else ctx.channel
            await self.send_custom_embed(channel, ctx.author, mode)
            if channel.id != ctx.channel.id:
                await ctx.send(f"📨 Đã gửi thử thông báo {label.lower()} sang {channel.mention}!")
        else:
            await ctx.send(f"⚠️ Cú pháp chưa đúng! Hãy gõ `!set{mode}` để mở bảng cấu hình.")

    @commands.command(name="setwelcome")
    @commands.has_permissions(manage_guild=True)
    async def setwelcome(self, ctx, target: Union[discord.TextChannel, str] = None):
        await self._handle_setup_command(ctx, "welcome", target)

    @setwelcome.error
    async def setwelcome_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")

    @commands.command(name="setgoodbye")
    @commands.has_permissions(manage_guild=True)
    async def setgoodbye(self, ctx, target: Union[discord.TextChannel, str] = None):
        await self._handle_setup_command(ctx, "goodbye", target)

    @setgoodbye.error
    async def setgoodbye_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")


async def setup(bot):
    await bot.add_cog(Welcome(bot))