import json
import os
import time
from pathlib import Path

import discord
from discord import app_commands

BASE_DIR = Path(__file__).resolve().parent
TOKEN_FILE = BASE_DIR / "token.txt"
# En Railway los datos van en un volumen (RAILWAY_VOLUME_MOUNT_PATH o DATA_DIR).
# En tu PC se guardan junto al bot.
DATA_DIR = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or os.getenv("DATA_DIR") or BASE_DIR)
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATA_FILE = DATA_DIR / "fichajes.json"

TITULO = "ROB RUN LOSSPAINROB"


# ---------- Token ----------
def obtener_token():
    """Busca el token en token.txt o lo pide por consola la primera vez."""
    token = os.getenv("DISCORD_TOKEN")
    if not token and TOKEN_FILE.exists():
        token = TOKEN_FILE.read_text(encoding="utf-8-sig").strip()
    if not token:
        try:
            token = input("Pega aquí el token de tu bot y pulsa Enter: ").strip()
        except EOFError:
            raise SystemExit("Falta la variable DISCORD_TOKEN (en Railway: pestaña Variables).")
        if token:
            TOKEN_FILE.write_text(token, encoding="utf-8")
            print("Token guardado en token.txt. La próxima vez no te lo pedirá.")
    return (token or "").strip().strip('"').strip("'")


# ---------- Datos ----------
# {"usuarios": {"<id>": {"total": segundos, "inicio": timestamp o None}},
#  "paneles": [{"canal": id, "mensaje": id}]}
def cargar():
    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    else:
        data = {}
    data.setdefault("usuarios", {})
    data.setdefault("paneles", [])
    return data


def guardar(data):
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def formatear(segundos):
    segundos = max(0, int(segundos))
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


def tiempo_total(u, ahora):
    """Total acumulado + la sesión en curso, si está fichado."""
    extra = ahora - u["inicio"] if u.get("inicio") else 0
    return u.get("total", 0) + extra


# ---------- Embeds ----------
def embed_panel(data):
    ahora = time.time()
    activos = [(uid, u) for uid, u in data["usuarios"].items() if u.get("inicio")]
    if activos:
        lineas = [f"🟢 <@{uid}>" for uid, _ in activos[:40]]
        if len(activos) > 40:
            lineas.append(f"… y {len(activos) - 40} más")
        jugando = "\n".join(lineas)
    else:
        jugando = "_Nadie fichado ahora mismo_"

    embed = discord.Embed(
        title=f"⏱️ FICHAJES · {TITULO}",
        description=(
            "Pulsa **Fichar** cuando empieces a jugar y **Dejar de fichar** cuando termines.\n\n"
            f"**Jugando ahora ({len(activos)}):**\n{jugando}"
        ),
        color=0x2ECC71,
    )
    embed.set_footer(text="Usa /verfichajes para ver el tiempo de cada uno")
    return embed


def embed_ranking(data):
    ahora = time.time()
    filas = sorted(
        ((uid, tiempo_total(u, ahora), bool(u.get("inicio"))) for uid, u in data["usuarios"].items()),
        key=lambda x: x[1],
        reverse=True,
    )
    embed = discord.Embed(title=f"📋 FICHAJES · {TITULO}", color=0x3498DB)
    if not filas:
        embed.description = "Todavía no ha fichado nadie."
        return embed

    medallas = {1: "🥇", 2: "🥈", 3: "🥉"}
    lineas = []
    for i, (uid, total, activo) in enumerate(filas[:40], start=1):
        marca = " 🟢" if activo else ""
        lineas.append(f"{medallas.get(i, f'**{i}.**')} <@{uid}> — **{formatear(total)}**{marca}")
    if len(filas) > 40:
        lineas.append(f"… y {len(filas) - 40} más")
    embed.description = "\n".join(lineas)
    embed.set_footer(text="🟢 = fichado ahora (su tiempo sigue contando)")
    return embed


# ---------- Botones del panel (persistentes) ----------
class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Fichar", style=discord.ButtonStyle.success, emoji="🟢", custom_id="fichajes:fichar")
    async def fichar(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = cargar()
        u = data["usuarios"].setdefault(str(interaction.user.id), {"total": 0, "inicio": None})
        if u["inicio"]:
            desde = time.time() - u["inicio"]
            await interaction.response.send_message(
                f"⚠️ Ya estás fichado desde hace **{formatear(desde)}**.", ephemeral=True
            )
            return
        u["inicio"] = time.time()
        guardar(data)
        await interaction.response.edit_message(embed=embed_panel(data))
        await interaction.followup.send("✅ Has fichado. ¡A jugar!", ephemeral=True)

    @discord.ui.button(label="Dejar de fichar", style=discord.ButtonStyle.danger, emoji="🔴", custom_id="fichajes:dejar")
    async def dejar(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = cargar()
        u = data["usuarios"].get(str(interaction.user.id))
        if not u or not u.get("inicio"):
            await interaction.response.send_message("⚠️ No estás fichado ahora mismo.", ephemeral=True)
            return
        sesion = time.time() - u["inicio"]
        u["total"] = u.get("total", 0) + sesion
        u["inicio"] = None
        guardar(data)
        await interaction.response.edit_message(embed=embed_panel(data))
        await interaction.followup.send(
            f"🔴 Has dejado de fichar.\n"
            f"⏱️ Esta sesión: **{formatear(sesion)}**\n"
            f"📊 Tu total: **{formatear(u['total'])}**",
            ephemeral=True,
        )


class ConfirmarReinicio(discord.ui.View):
    def __init__(self, cliente):
        super().__init__(timeout=30)
        self.cliente = cliente

    @discord.ui.button(label="Sí, reiniciar", style=discord.ButtonStyle.danger)
    async def si(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = cargar()
        ahora = time.time()
        # Todos vuelven a 0. Los que están jugando ahora siguen fichados, contando desde este momento.
        data["usuarios"] = {
            uid: {"total": 0, "inicio": ahora}
            for uid, u in data["usuarios"].items()
            if u.get("inicio")
        }
        guardar(data)
        self.stop()
        await interaction.response.edit_message(content="✅ Fichajes reiniciados a 0.", view=None)
        await self.cliente.actualizar_paneles()

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="Cancelado. No se ha borrado nada.", view=None)


class ConfirmarPonerACero(discord.ui.View):
    def __init__(self, cliente, usuario):
        super().__init__(timeout=30)
        self.cliente = cliente
        self.usuario = usuario

    @discord.ui.button(label="Sí, dejar a 0", style=discord.ButtonStyle.danger)
    async def si(self, interaction: discord.Interaction, button: discord.ui.Button):
        data = cargar()
        u = data["usuarios"].get(str(self.usuario.id))
        if u:
            u["total"] = 0
            guardar(data)
        self.stop()
        await interaction.response.edit_message(
            content=f"✅ Se ha dejado a **0** el tiempo de {self.usuario.mention}.", view=None
        )
        await self.cliente.actualizar_paneles()

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="Cancelado. No se ha cambiado nada.", view=None)


# ---------- Bot ----------
class FichajesBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(PanelView())  # los botones siguen funcionando tras reiniciar el bot
        await self.tree.sync()

    async def actualizar_paneles(self):
        data = cargar()
        embed = embed_panel(data)
        vivos = []
        for p in data["paneles"]:
            try:
                canal = self.get_channel(p["canal"]) or await self.fetch_channel(p["canal"])
                msg = await canal.fetch_message(p["mensaje"])
                await msg.edit(embed=embed)
                vivos.append(p)
            except (discord.NotFound, discord.Forbidden):
                continue
            except discord.HTTPException:
                vivos.append(p)
        if len(vivos) != len(data["paneles"]):
            data["paneles"] = vivos
            guardar(data)


bot = FichajesBot()


@bot.event
async def on_ready():
    print(f"Conectado como {bot.user}")


@bot.tree.command(name="panelfichajes", description="Publica el panel con los botones de fichar (solo admins)")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def panelfichajes(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los administradores pueden usar esto.", ephemeral=True)
        return
    await interaction.response.send_message(embed=embed_panel(cargar()), view=PanelView())
    msg = await interaction.original_response()
    data = cargar()
    data["paneles"].append({"canal": msg.channel.id, "mensaje": msg.id})
    guardar(data)


@bot.tree.command(name="verfichajes", description="Muestra el tiempo que lleva cada uno")
@app_commands.guild_only()
async def verfichajes(interaction: discord.Interaction):
    await interaction.response.send_message(embed=embed_ranking(cargar()))


@bot.tree.command(name="reiniciarfichajes", description="Pone a 0 el tiempo de todos (solo admins)")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def reiniciarfichajes(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los administradores pueden usar esto.", ephemeral=True)
        return
    await interaction.response.send_message(
        "⚠️ Vas a poner a **0** el tiempo de todos. Los que estén fichados ahora seguirán fichados, "
        "contando desde este momento.\n¿Seguro?",
        view=ConfirmarReinicio(bot),
        ephemeral=True,
    )


@bot.tree.command(name="quitarhoras", description="Quita horas a un usuario (solo admins)")
@app_commands.describe(
    usuario="Usuario al que quitar tiempo",
    horas="Horas a quitar (si no pones horas ni minutos, se le deja a 0)",
    minutos="Minutos a quitar",
)
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def quitarhoras(
    interaction: discord.Interaction,
    usuario: discord.Member,
    horas: app_commands.Range[int, 0, 10000] = 0,
    minutos: app_commands.Range[int, 0, 59] = 0,
):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los administradores pueden usar esto.", ephemeral=True)
        return

    data = cargar()
    u = data["usuarios"].get(str(usuario.id))
    if not u or u.get("total", 0) <= 0:
        await interaction.response.send_message(
            f"⚠️ {usuario.mention} no tiene tiempo acumulado.",
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return

    if horas == 0 and minutos == 0:
        await interaction.response.send_message(
            f"⚠️ No has indicado horas ni minutos. ¿Dejar a **0** el tiempo de {usuario.mention} "
            f"(ahora tiene **{formatear(u['total'])}**)?",
            view=ConfirmarPonerACero(bot, usuario),
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return

    quitar = horas * 3600 + minutos * 60
    antes = u["total"]
    u["total"] = max(0, antes - quitar)
    guardar(data)
    quitado = antes - u["total"]
    await interaction.response.send_message(
        f"✅ Se han quitado **{formatear(quitado)}** a {usuario.mention}.\n"
        f"📊 Total acumulado ahora: **{formatear(u['total'])}**",
        allowed_mentions=discord.AllowedMentions.none(),
    )
    await bot.actualizar_paneles()


if __name__ == "__main__":
    token = obtener_token()
    if not token:
        raise SystemExit("No se ha introducido ningún token.")
    bot.run(token)
