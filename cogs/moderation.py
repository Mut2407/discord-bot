from datetime import timedelta
import discord
from discord.ext import commands


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def check_mod_target(self, ctx, member: discord.Member, action_name: str):
        if member.id == ctx.author.id:
            return f"❌ Bạn không thể tự **{action_name}** chính mình."
        if member.id == self.bot.user.id:
            return f"❌ Bot không thể tự **{action_name}** chính mình."
        if member.id == ctx.guild.owner_id:
            return f"❌ Không thể **{action_name}** chủ sở hữu server."
        if ctx.author.id != ctx.guild.owner_id and member.top_role >= ctx.author.top_role:
            return f"❌ Bạn không thể **{action_name}** người có Role cao hơn hoặc ngang bằng bạn."
        if member.top_role >= ctx.guild.me.top_role:
            return f"❌ Bot không thể **{action_name}** người này vì Role của họ cao hơn hoặc ngang bằng Role của Bot."
        return None

    @commands.command(name='clear', aliases=['purge'])
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def clear(self, ctx, amount: int):
        if amount < 1 or amount > 100:
            await ctx.send("⚠️ Vui lòng nhập số lượng tin nhắn cần xóa từ **1 đến 100**! Ví dụ: `!clear 10`")
            return

        deleted = await ctx.channel.purge(limit=amount + 1)
        actual_deleted = max(0, len(deleted) - 1)

        embed = discord.Embed(
            title="🧹 Dọn dẹp tin nhắn",
            description=f"Đã xóa thành công **{actual_deleted} tin nhắn** bởi {ctx.author.mention}.",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed, delete_after=5)

    @clear.error
    async def clear_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Quản lý tin nhắn (Manage Messages)** để dùng lệnh này.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("❌ Bot thiếu quyền **Quản lý tin nhắn (Manage Messages)** để xóa tin nhắn.")
        elif isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!clear 10`")

    @commands.command(name='kick')
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "Không có lý do"):
        err_msg = self.check_mod_target(ctx, member, "Kick")
        if err_msg:
            await ctx.send(err_msg)
            return

        await member.kick(reason=f"{ctx.author}: {reason}")
        embed = discord.Embed(
            title="👢 Đã Kick thành viên",
            description=(
                f"**Thành viên:** {member.mention} (`{member.name}`)\n"
                f"**Người thực hiện:** {ctx.author.mention}\n"
                f"**Lý do:** {reason}"
            ),
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

    @kick.error
    async def kick_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Kick Members** để dùng lệnh này.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("❌ Bot thiếu quyền **Kick Members**.")
        elif isinstance(error, (commands.MissingRequiredArgument, commands.MemberNotFound)):
            await ctx.send("⚠️ Cú pháp chưa đúng hoặc không tìm thấy thành viên! Mẫu: `!kick @user [lý do]`")

    @commands.command(name='ban')
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason: str = "Không có lý do"):
        err_msg = self.check_mod_target(ctx, member, "Ban")
        if err_msg:
            await ctx.send(err_msg)
            return

        await member.ban(reason=f"{ctx.author}: {reason}")
        embed = discord.Embed(
            title="🔨 Đã Ban thành viên",
            description=(
                f"**Thành viên:** {member.mention} (`{member.name}`)\n"
                f"**Người thực hiện:** {ctx.author.mention}\n"
                f"**Lý do:** {reason}"
            ),
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)

    @ban.error
    async def ban_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Ban Members** để dùng lệnh này.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("❌ Bot thiếu quyền **Ban Members**.")
        elif isinstance(error, (commands.MissingRequiredArgument, commands.MemberNotFound)):
            await ctx.send("⚠️ Cú pháp chưa đúng hoặc không tìm thấy thành viên! Mẫu: `!ban @user [lý do]`")

    @commands.command(name='timeout', aliases=['mute'])
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def timeout(self, ctx, member: discord.Member, minutes: int, *, reason: str = "Không có lý do"):
        err_msg = self.check_mod_target(ctx, member, "Timeout")
        if err_msg:
            await ctx.send(err_msg)
            return

        if minutes < 0 or minutes > 40320:
            await ctx.send("⚠️ Thời gian Timeout phải từ **1 đến 40320 phút** (28 ngày), hoặc nhập **0** để gỡ Timeout.")
            return

        if minutes == 0:
            await member.timeout(None, reason=f"Gỡ timeout bởi {ctx.author}: {reason}")
            embed = discord.Embed(
                title="🔊 Đã gỡ Timeout",
                description=(
                    f"**Thành viên:** {member.mention}\n"
                    f"**Người thực hiện:** {ctx.author.mention}\n"
                    f"**Lý do:** {reason}"
                ),
                color=discord.Color.green()
            )
            await ctx.send(embed=embed)
            return

        await member.timeout(timedelta(minutes=minutes), reason=f"{ctx.author}: {reason}")
        embed = discord.Embed(
            title="🔇 Đã Timeout thành viên",
            description=(
                f"**Thành viên:** {member.mention}\n"
                f"**Thời lượng:** **{minutes} phút**\n"
                f"**Người thực hiện:** {ctx.author.mention}\n"
                f"**Lý do:** {reason}"
            ),
            color=discord.Color.dark_orange()
        )
        await ctx.send(embed=embed)

    @timeout.error
    async def timeout_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Bạn cần quyền **Timeout Members (Moderate Members)** để dùng lệnh này.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("❌ Bot thiếu quyền **Timeout Members (Moderate Members)**.")
        elif isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument, commands.MemberNotFound)):
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!timeout @user 10 [lý do]`")


async def setup(bot):
    await bot.add_cog(Moderation(bot))