import os
from dotenv import load_dotenv
import discord
from discord.ext import commands

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True


class Client(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix='!', intents=intents, help_command=None)

    async def setup_hook(self):
        for filename in sorted(os.listdir('./cogs')):
            if filename.endswith('.py') and not filename.startswith('_'):
                await self.load_extension(f'cogs.{filename[:-3]}')
                print(f'Loaded module: {filename}')

    async def on_ready(self):
        print(f'Logged on as {self.user}!')


client = Client()
client.run(os.getenv('BOT_TOKEN'))