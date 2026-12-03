from typing import Union
import discord
from discord.ext import commands
from database import load_data, save_data, get_guild_data


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def send_welcome_embed(self, channel, member):
        guild = member.guild
        embed = discord.Embed(
            title="👋 CHÀO MỪNG THÀNH VIÊN MỚI!",
            description=(
                f"Chào mừng {member.mention} đã gia nhập **{guild.name}**!\n"
                f"Chúc bạn có những phút giây trò chuyện vui vẻ cùng mọi người."
            ),
            color=discord.Color.green()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(
            name="👤 Thành viên",
            value=f"**{member.display_name}** (`{member.name}`)",
            inline=True
        )
        embed.add_field(
            name="👥 Tổng số thành viên",
            value=f"**#{guild.member_count}**",
            inline=True
        )
        embed.set_footer(
            text=f"ID: {member.id}",
            icon_url=guild.icon.url if guild.icon else None
        )
        try:
            await channel.send(content=f"Chào mừng {member.mention} đến với server! 🎉", embed=embed)
        except discord.Forbidden:
            pass

    async def send_goodbye_embed(self, channel, member):
        guild = member.guild
        embed = discord.Embed(
            title="🚪 TẠM BIỆT THÀNH VIÊN",
            description=(
                f"**{member.display_name}** (`{member.name}`) vừa rời khỏi **{guild.name}**.\n"
                f"Hẹn gặp lại bạn vào một ngày không xa!"
            ),
            color=discord.Color.red()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(
            name="👥 Thành viên còn lại",
            value=f"**{guild.member_count}** thành viên",
            inline=True
        )
        embed.set_footer(
            text=f"ID: {member.id}",
            icon_url=guild.icon.url if guild.icon else None
        )
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            pass

    @commands.Cog.listener()
    async def on_member_join(self, member):
        if member.bot:
            return
        data = load_data()
        guild_data = get_guild_data(data, member.guild.id)
        channel_id = guild_data.get("welcome_channel")
        if channel_id:
            channel = member.guild.get_channel(channel_id)
            if channel:
                await self.send_welcome_embed(channel, member)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        if member.bot:
            return
        data = load_data()
        guild_data = get_guild_data(data, member.guild.id)
        channel_id = guild_data.get("goodbye_channel")
        if channel_id:
            channel = member.guild.get_channel(channel_id)
            if channel:
                await self.send_goodbye_embed(channel, member)

    @commands.command(name='setwelcome')
    @commands.has_permissions(manage_guild=True)
    async def setwelcome(self, ctx, target: Union[discord.TextChannel, str]):
        data = load_data()
        guild_data = get_guild_data(data, ctx.guild.id)

        if isinstance(target, discord.TextChannel):
            guild_data["welcome_channel"] = target.id
            save_data(data)
            embed = discord.Embed(
                title="✅ Đã cài đặt kênh Chào mừng",
                description=f"Thông báo chào mừng thành viên mới sẽ được gửi tại {target.mention}.",
                color=discord.Color.green()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["off", "reset", "none", "tat"]:
            guild_data["welcome_channel"] = None
            save_data(data)
            embed = discord.Embed(
                title="🔄 Đã tắt thông báo Chào mừng",
                description="Bot sẽ không gửi thông báo khi có thành viên mới vào server.",
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() == "test":
            channel_id = guild_data.get("welcome_channel")
            channel = ctx.guild.get_channel(channel_id) if channel_id else ctx.channel
            await self.send_welcome_embed(channel, ctx.author)
            if channel.id != ctx.channel.id:
                await ctx.send(f"📨 Đã gửi thử thông báo chào mừng sang {channel.mention}!")
        else:
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập `!setwelcome #kênh`, `!setwelcome off` hoặc `!setwelcome test`.")

    @setwelcome.error
    async def setwelcome_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setwelcome #chat`")

    @commands.command(name='setgoodbye')
    @commands.has_permissions(manage_guild=True)
    async def setgoodbye(self, ctx, target: Union[discord.TextChannel, str]):
        data = load_data()
        guild_data = get_guild_data(data, ctx.guild.id)

        if isinstance(target, discord.TextChannel):
            guild_data["goodbye_channel"] = target.id
            save_data(data)
            embed = discord.Embed(
                title="✅ Đã cài đặt kênh Tạm biệt",
                description=f"Thông báo tạm biệt thành viên rời server sẽ được gửi tại {target.mention}.",
                color=discord.Color.green()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() in ["off", "reset", "none", "tat"]:
            guild_data["goodbye_channel"] = None
            save_data(data)
            embed = discord.Embed(
                title="🔄 Đã tắt thông báo Tạm biệt",
                description="Bot sẽ không gửi thông báo khi có thành viên rời server.",
                color=discord.Color.blue()
            )
            await ctx.send(embed=embed)
        elif isinstance(target, str) and target.lower() == "test":
            channel_id = guild_data.get("goodbye_channel")
            channel = ctx.guild.get_channel(channel_id) if channel_id else ctx.channel
            await self.send_goodbye_embed(channel, ctx.author)
            if channel.id != ctx.channel.id:
                await ctx.send(f"📨 Đã gửi thử thông báo tạm biệt sang {channel.mention}!")
        else:
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập `!setgoodbye #kênh`, `!setgoodbye off` hoặc `!setgoodbye test`.")

    @setgoodbye.error
    async def setgoodbye_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setgoodbye #chat`")


async def setup(bot):
    await bot.add_cog(Welcome(bot))