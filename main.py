import os
import json
import time
import random
from typing import Union
from dotenv import load_dotenv
import discord
from discord.ext import commands

load_dotenv()

DATA_FILE = "data/data.json"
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

class Client(commands.Bot):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.xp_cooldowns = {}

    async def on_ready(self):
        print(f'Logged on as {self.user}!')

    async def on_message(self, message):
        if message.author.bot:
            return

        # Chỉ cộng XP khi nhắn trong server và không phải lệnh '!'
        if message.guild and not message.content.startswith('!'):
            now = time.time()
            last_time = self.xp_cooldowns.get(message.author.id, 0)

            if now - last_time >= XP_COOLDOWN:
                self.xp_cooldowns[message.author.id] = now
                data = load_data()
                user_data = get_user_data(data, message.author.id)

                old_level = user_data["level"]
                xp_gain = random.randint(15, 25)
                user_data["xp"] += xp_gain

                leveled_up = False
                while user_data["xp"] >= user_data["level"] * 100:
                    user_data["xp"] -= user_data["level"] * 100
                    user_data["level"] += 1
                    leveled_up = True

                if leveled_up:
                    guild_data = get_guild_data(data, message.guild.id)
                    level_channel_id = guild_data.get("level_channel")
                    target_channel = (
                        message.guild.get_channel(level_channel_id)
                        if level_channel_id else None
                    )
                    if target_channel is None:
                        target_channel = message.channel

                    new_level = user_data["level"]
                    next_xp = new_level * 100

                    embed = discord.Embed(
                        title="🎉 CHÚC MỪNG THĂNG CẤP!",
                        description=f"Xin chúc mừng {message.author.mention} đã đạt cột mốc cấp độ mới!",
                        color=discord.Color.gold()
                    )
                    embed.set_thumbnail(url=message.author.display_avatar.url)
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
                        text=f"{message.guild.name} • Tiếp tục trò chuyện để nhận thêm XP!",
                        icon_url=message.guild.icon.url if message.guild.icon else None
                    )

                    try:
                        await target_channel.send(content=message.author.mention, embed=embed)
                    except discord.Forbidden:
                        pass

                save_data(data)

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
        name="🔹 Cơ bản (Đã hoạt động)",
        value="`!help` - Xem danh sách lệnh\n`!hello` - Bot chào bạn\n`!ping` - Kiểm tra độ trễ bot",
        inline=False
    )
    embed.add_field(
        name="💰 Tiền tệ (Đã hoạt động)",
        value="`!balance` - Xem số dư Coin\n`!daily` - Nhận 200 Coin mỗi ngày\n`!pay @user 100` - Chuyển Coin cho người khác",
        inline=False
    )
    embed.add_field(
        name="🏆 Cấp độ (Đã hoạt động)",
        value="`!rank` - Xem Level và XP hiện tại\n`!leaderboard` - Xem bảng xếp hạng cấp độ server\n`!setlevel #kênh` - Cài kênh thông báo lên cấp (`!setlevel off` để tắt)",
        inline=False
    )
    embed.add_field(
        name="🎲 Minigame (Task 4)",
        value="`!coinflip` | `!guess 5`",
        inline=False
    )
    embed.add_field(
        name="👋 Chào mừng & Tạm biệt (Task 5)",
        value="`!setwelcome #kênh` | `!setgoodbye #kênh`",
        inline=False
    )
    embed.add_field(
        name="🛡️ Quản trị (Task 6)",
        value="`!clear 10` | `!kick @user` | `!ban @user` | `!timeout @user 10`",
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
            description="Bot sẽ thông báo lên cấp trực tiếp tại kênh thành viên đang trò chuyện.",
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

client.run(os.getenv('BOT_TOKEN'))