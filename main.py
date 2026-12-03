import os
import json
import time
import random
from datetime import timedelta
from typing import Union
from dotenv import load_dotenv
import discord
from discord.ext import commands, tasks

load_dotenv()

DATA_FILE = "data.json"
DAILY_REWARD = 200
DAILY_COOLDOWN = 86400  # 24 giờ (giây)
XP_COOLDOWN = 10        # 10 giây giữa mỗi lần nhận XP khi chat

# --- HÀM XỬ LÝ DỮ LIỆU JSON ---

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "guilds": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"users": {}, "guilds": {}}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_user_data(data, user_id):
    uid = str(user_id)
    if "users" not in data:
        data["users"] = {}
    if uid not in data["users"]:
        data["users"][uid] = {
            "coins": 0,
            "last_daily": 0,
            "xp": 0,
            "level": 1
        }
    else:
        data["users"][uid].setdefault("coins", 0)
        data["users"][uid].setdefault("last_daily", 0)
        data["users"][uid].setdefault("xp", 0)
        data["users"][uid].setdefault("level", 1)
    return data["users"][uid]

def get_guild_data(data, guild_id):
    gid = str(guild_id)
    if "guilds" not in data:
        data["guilds"] = {}
    if gid not in data["guilds"]:
        data["guilds"][gid] = {
            "level_channel": None,
            "welcome_channel": None,
            "goodbye_channel": None
        }
    else:
        data["guilds"][gid].setdefault("level_channel", None)
        data["guilds"][gid].setdefault("welcome_channel", None)
        data["guilds"][gid].setdefault("goodbye_channel", None)
    return data["guilds"][gid]

# --- CẤU HÌNH BOT ---

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

class Client(commands.Bot):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.xp_cooldowns = {}

    async def on_ready(self):
        print(f'Logged on as {self.user}!')
        if not self.voice_xp_loop.is_running():
            self.voice_xp_loop.start()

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
        for guild in self.guilds:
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
        await self.wait_until_ready()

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

        await self.process_commands(message)

client = Client(command_prefix='!', intents=intents, help_command=None)

# --- TASK 1: CÁC LỆNH CƠ BẢN ---

@client.command(name='help')
async def help_command(ctx):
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

@client.command(name='hello')
async def hello(ctx):
    await ctx.send(f'Ramos chào bạn {ctx.author.mention}!')

@client.command(name='ping')
async def ping(ctx):
    latency = round(client.latency * 1000)
    await ctx.send(f'🏓 Pong! Độ trễ hiện tại: **{latency}ms**')

# --- TASK 2: HỆ THỐNG TIỀN TỆ (ECONOMY) ---

@client.command(name='balance', aliases=['bal'])
async def balance(ctx, member: discord.Member = None):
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

@client.command(name='daily')
async def daily(ctx):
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

@client.command(name='pay')
async def pay(ctx, member: discord.Member, amount: int):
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
async def pay_error(ctx, error):
    if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument, commands.MemberNotFound)):
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!pay @user 100`")

# --- TASK 3: HỆ THỐNG CẤP ĐỘ (LEVELING) ---

@client.command(name='setlevel')
@commands.has_permissions(manage_guild=True)
async def setlevel(ctx, target: Union[discord.TextChannel, str]):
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
async def setlevel_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setlevel #level-up`")

@client.command(name='rank')
async def rank(ctx, member: discord.Member = None):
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
async def rank_error(ctx, error):
    if isinstance(error, commands.MemberNotFound):
        await ctx.send("⚠️ Không tìm thấy thành viên này! Hãy dùng `!rank` hoặc `!rank @user`.")

@client.command(name='leaderboard', aliases=['lb', 'top'])
async def leaderboard(ctx):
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

# --- TASK 4: MINIGAMES (!coinflip, !guess) ---

@client.command(name='coinflip', aliases=['cf'])
async def coinflip(ctx, choice: str = None, bet: int = 0):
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
async def coinflip_error(ctx, error):
    if isinstance(error, commands.BadArgument):
        await ctx.send("⚠️ Số Coin cược phải là một số nguyên! Ví dụ: `!coinflip ngửa 50`")

@client.command(name='guess', aliases=['doanso'])
async def guess(ctx, number: int, bet: int = 0):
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
async def guess_error(ctx, error):
    if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!guess 5` hoặc `!guess 5 50` (để cược 50 Coin).")

# --- TASK 5: CHÀO MỪNG & TẠM BIỆT (!setwelcome, !setgoodbye) ---

@client.command(name='setwelcome')
@commands.has_permissions(manage_guild=True)
async def setwelcome(ctx, target: Union[discord.TextChannel, str]):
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
        await client.send_welcome_embed(channel, ctx.author)
        if channel.id != ctx.channel.id:
            await ctx.send(f"📨 Đã gửi thử thông báo chào mừng sang {channel.mention}!")
    else:
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập `!setwelcome #kênh`, `!setwelcome off` hoặc `!setwelcome test`.")

@setwelcome.error
async def setwelcome_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setwelcome #chat`")

@client.command(name='setgoodbye')
@commands.has_permissions(manage_guild=True)
async def setgoodbye(ctx, target: Union[discord.TextChannel, str]):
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
        await client.send_goodbye_embed(channel, ctx.author)
        if channel.id != ctx.channel.id:
            await ctx.send(f"📨 Đã gửi thử thông báo tạm biệt sang {channel.mention}!")
    else:
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập `!setgoodbye #kênh`, `!setgoodbye off` hoặc `!setgoodbye test`.")

@setgoodbye.error
async def setgoodbye_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Quản lý Server (Manage Server)** để dùng lệnh này.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Vui lòng tag kênh muốn cài đặt! Ví dụ: `!setgoodbye #chat`")

# --- TASK 6: NHÓM LỆNH QUẢN TRỊ (!clear, !kick, !ban, !timeout) ---

def check_mod_target(ctx, member: discord.Member, action_name: str):
    if member.id == ctx.author.id:
        return f"❌ Bạn không thể tự **{action_name}** chính mình."
    if member.id == client.user.id:
        return f"❌ Bot không thể tự **{action_name}** chính mình."
    if member.id == ctx.guild.owner_id:
        return f"❌ Không thể **{action_name}** chủ sở hữu server."
    if ctx.author.id != ctx.guild.owner_id and member.top_role >= ctx.author.top_role:
        return f"❌ Bạn không thể **{action_name}** người có Role cao hơn hoặc ngang bằng bạn."
    if member.top_role >= ctx.guild.me.top_role:
        return f"❌ Bot không thể **{action_name}** người này vì Role của họ cao hơn hoặc ngang bằng Role của Bot."
    return None

@client.command(name='clear', aliases=['purge'])
@commands.has_permissions(manage_messages=True)
@commands.bot_has_permissions(manage_messages=True)
async def clear(ctx, amount: int):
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
async def clear_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Quản lý tin nhắn (Manage Messages)** để dùng lệnh này.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Bot thiếu quyền **Quản lý tin nhắn (Manage Messages)** để xóa tin nhắn.")
    elif isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!clear 10`")

@client.command(name='kick')
@commands.has_permissions(kick_members=True)
@commands.bot_has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason: str = "Không có lý do"):
    err_msg = check_mod_target(ctx, member, "Kick")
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
async def kick_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Kick Members** để dùng lệnh này.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Bot thiếu quyền **Kick Members**.")
    elif isinstance(error, (commands.MissingRequiredArgument, commands.MemberNotFound)):
        await ctx.send("⚠️ Cú pháp chưa đúng hoặc không tìm thấy thành viên! Mẫu: `!kick @user [lý do]`")

@client.command(name='ban')
@commands.has_permissions(ban_members=True)
@commands.bot_has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason: str = "Không có lý do"):
    err_msg = check_mod_target(ctx, member, "Ban")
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
async def ban_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Ban Members** để dùng lệnh này.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Bot thiếu quyền **Ban Members**.")
    elif isinstance(error, (commands.MissingRequiredArgument, commands.MemberNotFound)):
        await ctx.send("⚠️ Cú pháp chưa đúng hoặc không tìm thấy thành viên! Mẫu: `!ban @user [lý do]`")

@client.command(name='timeout', aliases=['mute'])
@commands.has_permissions(moderate_members=True)
@commands.bot_has_permissions(moderate_members=True)
async def timeout(ctx, member: discord.Member, minutes: int, *, reason: str = "Không có lý do"):
    err_msg = check_mod_target(ctx, member, "Timeout")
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
async def timeout_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Bạn cần quyền **Timeout Members (Moderate Members)** để dùng lệnh này.")
    elif isinstance(error, commands.BotMissingPermissions):
        await ctx.send("❌ Bot thiếu quyền **Timeout Members (Moderate Members)**.")
    elif isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument, commands.MemberNotFound)):
        await ctx.send("⚠️ Cú pháp chưa đúng! Hãy nhập theo mẫu: `!timeout @user 10 [lý do]`")

client.run(os.getenv('BOT_TOKEN'))