import discord
import os #permet d'interagir avec le systeme
import asyncio

import database
from database import cursor
from database import db

from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv
load_dotenv() #permet de charger le token, stocker dans une variable d'environement

print("Lancement du bot...")
bot = commands.Bot(command_prefix="!", intents=discord.Intents.all())

@bot.event #décorateur permetant d'enregistré l'évenement
async def on_ready():
    await bot.tree.sync()
    print("Bot allumé + commandes sync !")

# | Evenements |
@bot.event
async def on_message(message:discord.Message):
    if message.author.bot: #Empeche le bot de s'auto appellé
        return
    
    #Vérifie le channel
    channel_author = message.channel.id
    cursor.execute("SELECT idchannel, statut_aov FROM infoserver WHERE id = ?", ("1"))
    rowchannel = cursor.fetchone()
    channel_send, statut_aov = rowchannel
    if rowchannel is None:
        print("ID channel introuvable dans la base de donné")
        return
    if channel_author != channel_send: #Vérifie que l'aov est envoyé dans le bon channel
        return
    
    #Vérifie que le message est bien action ou vérité

    content = message.content.lower()
    variantes = [
        "a ou v",
        "action ou verite",
        "action ou vérité",
        "a/v",
        "a ou vérité",
        "action ou v",
        "aov"
    ]

    if any(v in content for v in variantes):
        auteur = message.author
        iddiscord = message.id

        #Verifie qu'il y a pas un aov en cour
        if statut_aov != "END":
            msg = await message.channel.send("❌ Une action ou vérité est déjà en cours !")
            await msg.delete(delay=5) #Supprime le message du bot
            await message.delete(delay=5) #Supprime le message du joueur
            return

        #Vérifie les mentions
        if message.author in message.mentions:
            msg = await message.channel.send("❌ Tu ne peux pas te mentionner toi-même 😅")
            if message.channel.permissions_for(message.guild.me).manage_messages:
                await msg.delete(delay=5) #Supprime le message du bot
                await message.delete(delay=5) #Supprime le message du joueur
                print(iddiscord, auteur,"À essayer de se mentionner soi-même")
            return
        
        if not message.mentions:
            msg = await message.channel.send("❌ Tu dois mentionner un joueur ")
            if message.channel.permissions_for(message.guild.me).manage_messages:
                await msg.delete(delay=5) #Supprime le message du bot
                await message.delete(delay=5) #Supprime le message du joueur
                print(iddiscord, auteur,"N'a mentionné personne")
            return
        
        #Verifier que c'est pas le joueur précédant



        #Lance le aov
        joueur_cible = message.mentions[0]
        
        print(iddiscord, auteur, "A lancé une action ou vérité à", joueur_cible)
        cursor.execute("INSERT INTO logsgame (d_iddiscord, d_auteur, r_auteur, a_ou_v, statut) VALUES (?, ?, ?, ?, ?)",
                       (int(iddiscord), str(auteur), str(joueur_cible), "NULL", "CHOIX"))
        db.commit()
        #Passe le statut du jeu de END a JEU
        cursor.execute("UPDATE infoserver SET statut_aov = ?, joueuractuel = ? WHERE id = ?",
                       ("JEU", str(joueur_cible), "1"))
        db.commit()
        #Créer le thread
        parent_message_id = message.id
        thread = await message.create_thread(
            name=f"| Action ou Vérité | de {joueur_cible}",
            auto_archive_duration=60 # durée avant archivage auto (minutes)
        )

        #Créer et gére les boutons
        class AouVView(discord.ui.View):
            def __init__(self, joueur_cible, thread: discord.Thread, parent_message_id: int):
                super().__init__(timeout=3600)  # 60 minutes
                self.joueur_cible = joueur_cible
                self.thread = thread
                self.parent_message_id = parent_message_id #Stocke l'id du message initial

            # Désactive les boutons (UI)
            async def on_timeout(self):
                
                cursor.execute("UPDATE infoserver SET statut_aov = ? WHERE id = ?", ("END", "1"))
                db.commit()
                cursor.execute("UPDATE logsgame SET statut = ? WHERE statut = ?", ("TIME", "CHOIX"))
                db.commit()
                for item in self.children:
                    item.disabled = True
                
                try: #Supprime le message
                    await self.thread.parent.send("⏰ Temps écoulé ! Le thread est fermé. Relancez une partie avec un autre joueur.")
                    parent_msg = await self.thread.parent.fetch_message(self.parent_message_id)
                    await parent_msg.delete()
                    await self.thread.delete()
                except Exception as e:
                    print("Impossible de supprimer le message parent :", e)
                    pass
                
            #Zone pour Action
            @discord.ui.button(label="🔥 Action", style=discord.ButtonStyle.danger)
            async def action(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user != self.joueur_cible:
                    await interaction.response.send_message(
                        "❌ Ce n’est pas à toi de jouer !",
                        ephemeral=True
                    )
                    return

                await interaction.response.send_message(f"🔥 ACTION choisie ! Donne-lui une action, {auteur.mention}")
                cursor.execute("UPDATE logsgame SET a_ou_v = ?, statut = ? WHERE d_iddiscord = ? AND statut = ?",
                               ("A", "JEU", int(iddiscord), "CHOIX"))
                db.commit()
                cursor.execute("UPDATE infoserver SET statut_aov = ? WHERE id = ?", ("END", "1"))
                db.commit()
                self.stop()

            #Zone pour Vérité
            @discord.ui.button(label="✅ Vérité", style=discord.ButtonStyle.success)
            async def verite(self, interaction: discord.Interaction, button: discord.ui.Button):
                if interaction.user != self.joueur_cible:
                    await interaction.response.send_message(
                        "❌ Ce n’est pas à toi de jouer !",
                        ephemeral=True
                    )
                    return

                await interaction.response.send_message(f"✅ VÉRITÉ choisie ! Pose ta question, {auteur.mention}")
                cursor.execute("UPDATE logsgame SET a_ou_v = ?, statut = ? WHERE d_iddiscord = ? AND statut = ?",
                               ("V", "JEU", int(iddiscord), "CHOIX"))
                db.commit()
                cursor.execute("UPDATE infoserver SET statut_aov = ? WHERE id = ?", ("END", "1"))
                db.commit()
                self.stop()
        #Envoie le message dans le thread avec les boutons
        view = AouVView(joueur_cible, thread, parent_message_id)
        await thread.send(
            "👀 Action ou Vérité ?",
            view=view)
    else:
        msg = await message.channel.send("❌ Ce channel vous permet seulement de lancer une action ou une vérité")
        await msg.delete(delay=5) #Supprime le message du bot
        await message.delete(delay=5) #Supprime le message du joueur
    return




# | Commandes |
@bot.tree.command(name="reset_salon", description="Restaure le salon")
async def reset_salon(interaction: discord.Interaction):
    user = interaction.user
    iddiscord = interaction.user.id
    #Vérifie les permissions
    if not interaction.user.guild_permissions.manage_channels:
        await interaction.response.send_message(
            "❌ Tu n’as pas la permission.",
            ephemeral=True
        )
        print(iddiscord, user,"a essayé d'utiliser /reset_salon, mais n'a pas les permissions")
        return
    
    #Empêche de supprimer d'autres salons
    cursor.execute("SELECT idchannel FROM infoserver WHERE id = ?", ("1"))
    rowid = cursor.fetchone()
    channel_delete = int(rowid[0])
    if interaction.channel.id != channel_delete:
        await interaction.response.send_message(
            "❌ Cette commande ne peut être utilisée ici.",
            ephemeral=True
        )
        print(iddiscord, user,"a essayé d'utiliser /reset_salon, mais dans le mauvais channel")
        return
    
    channel = interaction.channel
    guild = interaction.guild
    #Sauvegarde les infos du salon
    name = channel.name
    category = channel.category
    position = channel.position
    overwrites = channel.overwrites

    await interaction.response.defer(ephemeral=True)

    #Supprime le salon
    await channel.delete(reason="Reset salon")

    #Recrée le salon
    new_channel = await guild.create_text_channel(
        name=name,
        category=category,
        overwrites=overwrites,
        position=position
    )
    #Met a jour la DB
    id_new_channel = new_channel.id
    cursor.execute("UPDATE infoserver SET idchannel = ? WHERE id = ?", (id_new_channel, "1"))
    db.commit()
    print(iddiscord, user,"a utilisée /reset_salon")

@bot.tree.command(name="regle", description="Affiche les règles")
async def regle(interaction: discord.Interaction):
    user = interaction.user
    iddiscord = interaction.user.id

    cursor.execute("SELECT idrole, idchannel FROM infoserver WHERE id = ?", ("1"))
    rowid = cursor.fetchone()
    idrole, idchannel = rowid
    
    #Verifié qu'il possède le role Fidèle
    if not discord.utils.get(interaction.user.roles, id=idrole):
        await interaction.response.send_message(
            "❌ Tu dois avoir le rôle **Fidèle** pour utiliser cette commande.",
            ephemeral=True
        )
        print(iddiscord, user, "a essayé d'utiliser /regle mais n'a pas le rôle")
        return
    
    #Verifié qu'il est dans le bons channel
    channel_author = interaction.channel.id
    if channel_author != idchannel:
        await interaction.response.send_message(
            "❌ Tu n'est pas dans le bon salon !",
            ephemeral=True
        )
        print(iddiscord, user, "a essayé d'utiliser /regle mais pas dans le bon salon")
        return

    # | Les embeds |
    embed = discord.Embed(
        title="🦊 RÈGLEMENT SALON ACTION OU VÉRITÉ",
        description='Salon réservé aux membres **"Fidèles"**',
        color=discord.Color.yellow()
    )
    embed.add_field(
        name="📜 RÈGLES DE BASE",
        value=(
            "🔄 **1. TOUR DE JEU**\n"
            "Chacun son tour : Attendez votre tour pour poser une question ou donner une action.\n"
            "Transmission obligatoire : Après avoir reçu une action/vérité, vous devez donner le choix à quelqu'un d'autre.\n"
            "Pas de \"ping-pong\" : interdit de se renvoyer constamment des actions/vérités entre 2–3 joueurs.\n\n"
        ),
        inline=False
    )
    embed.add_field(
        name="⏱️ **2. TEMPS DE RÉPONSE**",
        value=(
            "3 à 6 minutes maximum pour répondre à une action ou vérité.\n"
            "Dépassement du temps = passage automatique au joueur suivant.\n"
            "En cas d'absence, prévenez les autres joueurs.\n\n"
        ),
        inline=False
    )
    embed.add_field(
        name="⛔ **3. LIMITATIONS ET INTERDICTIONS**",
        value=(
            "**Actions spéciales :**\n"
            "\"Ne choisis que action\" : limité à un nombre défini d'actions ou jusqu'à la fin du jeu.\n"
            "Actions nécessitant une autorisation Staff : **INTERDITES**\n\n"
            "**Contenu sensible :**\n"
            "Refus autorisé pour demandes de nudes / contenu sensible.\n"
            "Respectez les limites de chacun, sans insister.\n\n"
            "Répétitions :\n\n"
            "Une même question/action ne peut pas être posée plus d'une fois au même joueur\n"
            "Variez vos questions pour maintenir le jeu intéressant\n\n" 
            "Une même question/action ne peut pas être posée plus d'une fois au même joueur\n" 
            "Variez vos questions pour maintenir le jeu intéressant\n\n"
        ),
        inline=False
    )
    embed.add_field(
        name="💬 **ORGANISATION DU SALON**",
        value=(
            "🧵 **FILS DE DISCUSSION OBLIGATOIRES**\n\n" 
            "Tous les commentaires liés à une action/vérité doivent être postés dans les fils\n"
            "Gardez le salon principal propre pour le jeu uniquement\n" 
            "Utilisez les fils pour réactions, discussions ou précisions\n\n" 
        ),
        inline=False
    )
    embed.add_field(
        name="🔒 **CONFIDENTIALITÉ**",
        value=(
            "Vos conversations privées et idéaux personnels ne doivent PAS être publiés dans le salon\n" 
            "Ce qui se dit en privé reste en privé\n" 
            "Respectez l'intimité de chacun\n\n"
        ),
        inline=False
    )
    embed.add_field(
        name="⚖️ **SANCTIONS**",
        value=(
            "📊 Échelle des sanctions\n\n" 
            "Avertissement simple (1ère infraction)\n" 
            "Perte d'XP (récidive)\n" 
            "Exclusion temporaire du salon (infractions multiples)\n" 
            "Exclusion définitive du serveur (cas graves)\n\n"
        ),
        inline=False
    )
    embed.add_field(
        name="🛰️ **FONCTIONNEMENT**",
        value=(
            "◽ Pour lancer une action ou une vérité, écrivent : @votrecible action ou verite ?\n"
            "◽ Puis le joueur cible a 1h pour cliquer sur Action ou Vérité, au-delà du temps, la partie devra être relancée\n"
        ),
        inline=False
    )
    embed.set_footer(text="Amusez-vous bien en respectant ces règles ! 🎉\n" 
    "Le non-respect de ce règlement peut entraîner la perte de votre accès au salon et des sanctions sur le serveur."
    )

    await interaction.response.send_message(embed=embed)
    print(iddiscord, user, "a utilisé /regle")

@bot.tree.command(name="relance", description="Permet de relancer la partie quand le joueur cible est inactif")
async def relance(interaction: discord.Interaction):
    user = interaction.user
    iddiscord = interaction.user.id

    cursor.execute("SELECT idrole, idchannel FROM infoserver WHERE id = ?", ("1"))
    rowid = cursor.fetchone()
    idrole, idchannel = rowid

    #Verifié qu'il possède le role Fidèle
    if not discord.utils.get(interaction.user.roles, id=idrole):
        await interaction.response.send_message(
            "❌ Tu dois avoir le rôle **Fidèle** pour utiliser cette commande.",
            ephemeral=True
        )
        print(iddiscord, user, "a essayé d'utiliser /regle mais n'a pas le rôle")
        return
    
    #Verifie le channel
    if interaction.channel.id != idchannel:
        await interaction.response.send_message(
            "❌ Cette commande ne peut être utilisée ici.",
            ephemeral=True
        )
        print(iddiscord, user,"a essayé d'utiliser /relance, mais dans le mauvais channel")
        return
    
    #Verifie la db si statut_aov, et déjà en END
    cursor.execute("SELECT statut_aov FROM infoserver WHERE id = ?", ("1"))
    row = cursor.fetchone()
    if str(row[0]) == "END":
        await interaction.response.send_message(
            "Le jeu peut déjà être relancé !",
            ephemeral=True
        )
        return

    #Mj la DB
    cursor.execute("UPDATE infoserver SET statut_aov = ? WHERE id = ?", ("END", "1"))
    db.commit()
    cursor.execute("UPDATE logsgame SET statut = ? WHERE statut = ?", ("TIME", "CHOIX"))
    db.commit()
    await interaction.response.send_message(
            "Relance effectuée ✅ un nouveau joueur peut être mentionné !",
            ephemeral=True
        )
    print(iddiscord, user, "a utilisé /relance")

bot.run(os.getenv('DISCORD_TOKEN'))