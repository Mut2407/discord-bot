import random
import discord
from discord.ext import commands
from database import load_data, save_data, get_user_data


class Minigames(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name='coinflip', aliases=['cf'])
    async def coinflip(self, ctx, choice: str = None, bet: int = 0):
        coin_result = random.choice(["ngửa", "sấp"])
        result_label = "🌕 Mặt Ngửa (Heads)" if coin_result == "ngửa" else "🌑 Mặt Sấp (Tails)"

        if choice is None:
            embed = discord.Embed(
                title="🪙 Tung đồng xu",
                description=f"{ctx.author.mention} đã tung đồng xu!\nKết quả: **{result_label}**",
                color=discord.Color.gold()
            )
            await ctx.send(embed=embed)
            return

        c = choice.lower()
        if c in ["ngửa", "ngua", "heads", "head", "h", "n"]:
            user_pick = "ngửa"
        elif c in ["sấp", "sap", "tails", "tail", "t", "s"]:
            user_pick = "sấp"
        else:
            await ctx.send(
                "⚠️ Lựa chọn không hợp lệ! Hãy gõ `!coinflip` để tung xu ngẫu nhiên, "
                "hoặc `!coinflip ngửa 50` / `!coinflip sấp 50` để đặt cược."
            )
            return

        if bet < 0:
            await ctx.send("❌ Số Coin cược không được âm!")
            return

        pick_label = "🌕 Mặt Ngửa" if user_pick == "ngửa" else "🌑 Mặt Sấp"
        is_win = (user_pick == coin_result)

        if bet > 0:
            data = load_data()
            user_data = get_user_data(data, ctx.author.id)

            if user_data["coins"] < bet:
                await ctx.send(
                    f"❌ Bạn không đủ Coin để cược! Số dư hiện tại: **{user_data['coins']:,} Coin**."
                )
                return

            if is_win:
                user_data["coins"] += bet
                save_data(data)
                embed = discord.Embed(
                    title="🎉 Tung xu — CHIẾN THẮNG!",
                    description=(
                        f"Bạn chọn: **{pick_label}**\n"
                        f"Kết quả: **{result_label}**\n\n"
                        f"Bạn thắng **{bet:,} Coin** 🪙!\n"
                        f"Số dư hiện tại: **{user_data['coins']:,} Coin**"
                    ),
                    color=discord.Color.green()
                )
            else:
                user_data["coins"] -= bet
                save_data(data)
                embed = discord.Embed(
                    title="💸 Tung xu — THUA CUỘC!",
                    description=(
                        f"Bạn chọn: **{pick_label}**\n"
                        f"Kết quả: **{result_label}**\n\n"
                        f"Bạn mất **{bet:,} Coin** 🪙.\n"
                        f"Số dư còn lại: **{user_data['coins']:,} Coin**"
                    ),
                    color=discord.Color.red()
                )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title="🪙 Kết quả tung xu",
            description=(
                f"Bạn chọn: **{pick_label}**\n"
                f"Kết quả: **{result_label}**\n\n"
                + ("🎉 **Bạn đã đoán chính xác!**" if is_win else "😅 **Tiếc quá, sai mất rồi!**")
            ),
            color=discord.Color.green() if is_win else discord.Color.orange()
        )
        await ctx.send(embed=embed)

    @coinflip.error
    async def coinflip_error(self, ctx, error):
        if isinstance(error, commands.BadArgument):
            await ctx.send("⚠️ Số Coin cược phải là một số nguyên! Ví dụ: `!coinflip ngửa 50`")

    @commands.command(name='guess', aliases=['doanso'])
    async def guess(self, ctx, number: int, bet: int = 0):
        if number < 1 or number > 10:
            await ctx.send("⚠️ Vui lòng chọn một số từ **1 đến 10**! Ví dụ: `!guess 5`")
            return
        if bet < 0:
            await ctx.send("❌ Số Coin cược không được âm!")
            return

        data = load_data()
        user_data = get_user_data(data, ctx.author.id)

        if bet > 0 and user_data["coins"] < bet:
            await ctx.send(
                f"❌ Bạn không đủ Coin để cược! Số dư hiện tại: **{user_data['coins']:,} Coin**."
            )
            return

        secret = random.randint(1, 10)
        is_win = (number == secret)

        if is_win:
            reward = bet * 5 if bet > 0 else 50
            user_data["coins"] += reward
            save_data(data)

            mode_note = f"thắng gấp 5 lần tiền cược: **+{reward:,} Coin**" if bet > 0 else f"nhận thưởng: **+{reward:,} Coin**"
            embed = discord.Embed(
                title="🎯 Đoán số — CHÍNH XÁC!",
                description=(
                    f"Con số của {ctx.author.mention}: **`{number}`**\n"
                    f"Số bí mật của Bot: **`{secret}`**\n\n"
                    f"🎉 Chúc mừng! Bạn {mode_note} 🪙!\n"
                    f"Số dư hiện tại: **{user_data['coins']:,} Coin**"
                ),
                color=discord.Color.green()
            )
        else:
            if bet > 0:
                user_data["coins"] -= bet
                save_data(data)
                result_note = f"Bạn mất **{bet:,} Coin** 🪙.\nSố dư còn lại: **{user_data['coins']:,} Coin**"
            else:
                result_note = "Chúc bạn may mắn lần sau!"

            embed = discord.Embed(
                title="🎲 Đoán số — CHƯA ĐÚNG RỒI!",
                description=(
                    f"Con số của {ctx.author.mention}: **`{number}`**\n"
                    f"Số bí mật của Bot: **`{secret}`**\n\n"
                    f"{result_note}"
                ),
                color=discord.Color.red() if bet > 0 else discord.Color.orange()
            )

        await ctx.send(embed=embed)

    @guess.error
    async def guess_error(self, ctx, error):
        if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
            await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!guess 5` hoặc `!guess 5 50` (để cược 50 Coin).")


async def setup(bot):
    await bot.add_cog(Minigames(bot))