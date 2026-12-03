import discord
from discord.ext import commands


class General(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name='help')
    async def help_command(self, ctx):
        embed = discord.Embed(
            title="📜 Danh sách lệnh của Bot",
            description="Sử dụng tiền tố `!` trước mỗi lệnh để tương tác.",
            color=discord.Color.blue()
        )
        embed.add_field(
            name="🔹 Cơ bản",
            value="`!help` - Xem danh sách lệnh\n`!hello` - Bot chào bạn\n`!ping` - Kiểm tra độ trễ bot",
            inline=False
        )
        embed.add_field(
            name="💰 Tiền tệ",
            value="`!balance` - Xem số dư Coin\n`!daily` - Nhận 200 Coin mỗi ngày\n`!pay @user 100` - Chuyển Coin cho người khác",
            inline=False
        )
        embed.add_field(
            name="🏆 Cấp độ (Chat & Voice)",
            value="`!rank` - Xem Level và XP hiện tại\n`!leaderboard` - Xem bảng xếp hạng cấp độ server\n`!setlevel #kênh` - Cài kênh thông báo lên cấp (`!setlevel off` để tắt)",
            inline=False
        )
        embed.add_field(
            name="🎲 Minigame",
            value=(
                "`!coinflip` - Tung xu ngẫu nhiên (hoặc `!coinflip ngửa 50` để cược)\n"
                "`!guess 5` - Đoán số từ 1–10 (hoặc `!guess 5 50` để cược)"
            ),
            inline=False
        )
        embed.add_field(
            name="👋 Chào mừng & Tạm biệt",
            value=(
                "`!setwelcome #kênh` - Cài kênh chào mừng (`off` để tắt, `test` để thử)\n"
                "`!setgoodbye #kênh` - Cài kênh tạm biệt (`off` để tắt, `test` để thử)"
            ),
            inline=False
        )
        embed.add_field(
            name="🛡️ Quản trị",
            value=(
                "`!clear 10` - Xóa 10 tin nhắn gần nhất\n"
                "`!kick @user [lý do]` - Kick thành viên khỏi server\n"
                "`!ban @user [lý do]` - Ban thành viên khỏi server\n"
                "`!timeout @user 10 [lý do]` - Timeout 10 phút (`0` để gỡ)"
            ),
            inline=False
        )
        await ctx.send(embed=embed)

    @commands.command(name='hello')
    async def hello(self, ctx):
        await ctx.send(f'Ramos chào bạn {ctx.author.mention}!')

    @commands.command(name='ping')
    async def ping(self, ctx):
        latency = round(self.bot.latency * 1000)
        await ctx.send(f'🏓 Pong! Độ trễ hiện tại: **{latency}ms**')


async def setup(bot):
    await bot.add_cog(General(bot))