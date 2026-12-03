import time
import discord
from discord.ext import commands
from database import load_data, save_data, get_user_data

DAILY_REWARD = 200
DAILY_COOLDOWN = 86400  # 24 giờ (giây)


class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name='balance', aliases=['bal'])
    async def balance(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        data = load_data()
        user_data = get_user_data(data, target.id)
        save_data(data)

        embed = discord.Embed(
            title="💳 Số dư tài khoản",
            description=f"Thành viên: {target.mention}\nSố dư hiện tại: **{user_data['coins']:,} Coin** 🪙",
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed)

    @commands.command(name='daily')
    async def daily(self, ctx):
        data = load_data()
        user_data = get_user_data(data, ctx.author.id)
        now = time.time()
        elapsed = now - user_data["last_daily"]

        if elapsed < DAILY_COOLDOWN:
            remaining = int(DAILY_COOLDOWN - elapsed)
            hours, remainder = divmod(remaining, 3600)
            minutes, seconds = divmod(remainder, 60)
            await ctx.send(
                f"⏳ {ctx.author.mention}, bạn đã nhận thưởng hôm nay rồi! "
                f"Vui lòng quay lại sau **{hours} giờ {minutes} phút {seconds} giây**."
            )
            return

        user_data["coins"] += DAILY_REWARD
        user_data["last_daily"] = now
        save_data(data)

        embed = discord.Embed(
            title="🎁 Điểm danh hằng ngày",
            description=(
                f"{ctx.author.mention} đã nhận thành công **{DAILY_REWARD:,} Coin** 🪙!\n"
                f"Số dư mới: **{user_data['coins']:,} Coin**"
            ),
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)

    @commands.command(name='pay')
    async def pay(self, ctx, member: discord.Member, amount: int):
        if member.bot:
            await ctx.send("❌ Bạn không thể chuyển Coin cho Bot.")
            return
        if member.id == ctx.author.id:
            await ctx.send("❌ Bạn không thể tự chuyển Coin cho chính mình.")
            return
        if amount <= 0:
            await ctx.send("❌ Số Coin chuyển phải lớn hơn `0`.")
            return

        data = load_data()
        sender_data = get_user_data(data, ctx.author.id)
        receiver_data = get_user_data(data, member.id)

        if sender_data["coins"] < amount:
            await ctx.send(
                f"❌ Bạn không đủ Coin! Số dư hiện tại của bạn chỉ có **{sender_data['coins']:,} Coin**."
            )
            return

        sender_data["coins"] -= amount
        receiver_data["coins"] += amount
        save_data(data)

        embed = discord.Embed(
            title="💸 Chuyển tiền thành công",
            description=(
                f"{ctx.author.mention} đã chuyển **{amount:,} Coin** 🪙 cho {member.mention}.\n"
                f"Số dư còn lại của bạn: **{sender_data['coins']:,} Coin**"
            ),
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)

    @pay.error
    async def pay_error(self, ctx, error):
        if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument, commands.MemberNotFound)):
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!pay @user 100`")


async def setup(bot):
    await bot.add_cog(Economy(bot))