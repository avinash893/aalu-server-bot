"""
Tillu Bot-Need Analyzer & Discord Auto-Provisioner
--------------------------------------------------
Allows Server Owners, Admins, and Operators to describe what kind of bot or
automation they need in natural language (e.g. "we need an anti-raid + ticket bot",
"analyze what bot our operator needs for Valorant scrims and add it to discord").

Tillu:
1. Audits already-installed bots in the Discord guild + native Tillu capabilities.
2. Analyzes the operator's requirements (deterministic + optional LLM refinement).
3. Selects the best verified Discord bot(s) with scoped least-privilege OAuth2 permissions.
4. Provisions any missing Discord category, channels, roles, and setup instructions,
   and delivers 1-click OAuth2 Add-to-Discord buttons (and activates native Tillu features).
"""

import re
import json
import logging
from typing import Dict, Any, List, Optional, Tuple, Callable
import discord

logger = logging.getLogger("TilluBotNeedAnalyzer")

# Curated catalog of verified, active Discord bots with tailored OAuth2 permissions
# and recommended server channel/role blueprints.
BOT_CAPABILITY_CATALOG: List[Dict[str, Any]] = [
    {
        "key": "carl-bot",
        "name": "Carl-bot",
        "client_id": "235148963503957990",
        "permissions": "268823670",  # Manage Roles, Channels, Messages, Embeds, Reactions, Kick/Ban
        "categories": ["reaction_roles", "moderation", "logging", "welcome", "polls", "automod"],
        "keywords": [
            "reaction role", "self role", "auto role", "roles", "onboarding", "welcome",
            "automod", "modlog", "audit log", "logging", "embed", "custom command", "poll", "triggers",
        ],
        "summary": "Best all-rounder for Reaction Roles, detailed mod/audit logs, welcome messages, and AutoMod.",
        "starter_commands": ["?rr make", "?logs", "?welcome", "?automod"],
        "blueprint": {
            "category": "⚙️ Community & Roles",
            "role": "Reaction Roles Manager",
            "channels": [
                {"name": "get-roles", "topic": "Pick your game & notification roles here using Carl-bot reaction roles.", "read_only_for_members": True},
                {"name": "server-logs", "topic": "Automated Carl-bot audit, edit, delete, and join/leave logs.", "staff_only": True},
            ],
        },
    },
    {
        "key": "dyno",
        "name": "Dyno",
        "client_id": "155149108183695360",
        "permissions": "268823638",
        "categories": ["moderation", "automod", "logging", "welcome"],
        "keywords": [
            "moderation", "mod", "warn", "mute", "timeout", "ban", "kick", "anti spam",
            "antispam", "automod", "slowmode", "purge", "staff", "operator", "discipline",
        ],
        "summary": "Heavy-duty moderation & AutoMod bot with warnings, timed mutes, anti-spam, and web dashboard.",
        "starter_commands": ["?warn @user <reason>", "?mute @user 15m", "?modlogs @user", "?slowmode 5"],
        "blueprint": {
            "category": "🛡️ Moderation & Security",
            "role": "Moderation Bot",
            "channels": [
                {"name": "mod-logs", "topic": "Dyno moderation action logs (warns, mutes, bans).", "staff_only": True},
                {"name": "mod-commands", "topic": "Private operator channel to run Dyno & Tillu moderation commands.", "staff_only": True},
            ],
        },
    },
    {
        "key": "sapphire",
        "name": "Sapphire",
        "client_id": "678344927997853742",
        "permissions": "268823670",
        "categories": ["welcome", "verification", "moderation", "reaction_roles", "logging", "social_alerts"],
        "keywords": [
            "welcome card", "greet", "goodbye", "button role", "dropdown role", "verify",
            "verification", "twitch alert", "youtube alert", "social alert", "moderation", "sapphire",
        ],
        "summary": "Modern dashboard bot for button/dropdown roles, welcome embeds, verification, and YouTube/Twitch alerts.",
        "starter_commands": ["/setup", "/messages", "/roles"],
        "blueprint": {
            "category": "✨ Onboarding & Alerts",
            "role": "Community System",
            "channels": [
                {"name": "verify-here", "topic": "Click the verification button to unlock the server.", "read_only_for_members": True},
                {"name": "stream-alerts", "topic": "Automated YouTube/Twitch go-live notifications.", "read_only_for_members": True},
            ],
        },
    },
    {
        "key": "wick",
        "name": "Wick",
        "client_id": "536991182035746816",
        "permissions": "8",  # Anti-nuke requires high hierarchy/Admin
        "categories": ["security", "anti_nuke", "anti_raid", "verification"],
        "keywords": [
            "anti nuke", "antinuke", "anti raid", "antiraid", "raid", "nuke", "security",
            "captcha", "alt account", "scam link", "phishing", "protect", "verification", "lockdown",
        ],
        "summary": "Enterprise-grade Anti-Nuke, Anti-Raid, Captcha verification, and scam-link quarantine.",
        "starter_commands": ["w!setup", "w!quarantine", "w!lockdown"],
        "blueprint": {
            "category": "🛡️ Anti-Raid & Security",
            "role": "Security Guard",
            "channels": [
                {"name": "security-alerts", "topic": "Anti-nuke & raid quarantine logs.", "staff_only": True},
                {"name": "captcha-verify", "topic": "Complete security verification to access channels.", "read_only_for_members": True},
            ],
        },
    },
    {
        "key": "ticket-tool",
        "name": "Ticket Tool",
        "client_id": "557628352828014614",
        "permissions": "268561488",
        "categories": ["tickets", "support"],
        "keywords": [
            "ticket", "tickets", "support", "helpdesk", "modmail", "report", "complaint",
            "ban appeal", "partnership", "application", "staff help",
        ],
        "summary": "Button-based private support tickets for bug reports, ban appeals, and partnership inquiries.",
        "starter_commands": ["$new", "$panel", "$close", "$transcript"],
        "blueprint": {
            "category": "📩 Support Desk",
            "role": "Support Staff",
            "channels": [
                {"name": "create-ticket", "topic": "Open a private support ticket with staff using the panel below.", "read_only_for_members": True},
                {"name": "ticket-transcripts", "topic": "Archived transcripts from closed support tickets.", "staff_only": True},
            ],
        },
    },
    {
        "key": "green-bot",
        "name": "Green-Bot",
        "client_id": "783708073390112830",
        "permissions": "3147776",  # Connect, Speak, Send, Embed
        "categories": ["music", "voice"],
        "keywords": [
            "music", "song", "songs", "playlist", "spotify", "lofi", "radio", "vc music",
            "audio", "dj", "play music", "chill vc",
        ],
        "summary": "Reliable Discord VC music bot supporting playlists, queue controls, and 24/7 playback.",
        "starter_commands": ["/play <song>", "/skip", "/queue", "/247"],
        "blueprint": {
            "category": "🎵 Music & Chill Lounge",
            "role": "DJ",
            "channels": [
                {"name": "music-requests", "topic": "Request songs & manage the VC music queue here.", "read_only_for_members": False},
            ],
            "voice_channels": ["🎧 Music & Chill VC"],
        },
    },
    {
        "key": "arcane",
        "name": "Arcane",
        "client_id": "437808476106784770",
        "permissions": "268504064",
        "categories": ["leveling", "xp", "engagement"],
        "keywords": [
            "level", "leveling", "xp", "rank card", "role reward", "activity", "voice xp",
            "leaderboard", "active member",
        ],
        "summary": "Clean XP & Leveling bot with customizable rank cards, voice XP, and auto role rewards.",
        "starter_commands": ["/rank", "/leaderboard", "/levelrewards"],
        "blueprint": {
            "category": "🏆 Progression & Ranks",
            "role": "XP Booster",
            "channels": [
                {"name": "rank-ups", "topic": "Level-up announcements and rank card checks (/rank).", "read_only_for_members": False},
            ],
        },
    },
    {
        "key": "giveawaybot",
        "name": "GiveawayBot",
        "client_id": "294882584201003009",
        "permissions": "2147601472",
        "categories": ["giveaways", "events"],
        "keywords": [
            "giveaway", "giveaways", "raffle", "prize", "nitro drop", "vp giveaway",
            "drop", "winner", "contest",
        ],
        "summary": "Fast one-click reaction & button giveaways with instant winner rolls and rerolls.",
        "starter_commands": ["/gcreate", "/gstart <time> <winners> <prize>", "/greroll"],
        "blueprint": {
            "category": "🎁 Giveaways & Drops",
            "role": "Giveaway Host",
            "channels": [
                {"name": "giveaways", "topic": "Community giveaways — click the reaction/button to enter!", "read_only_for_members": True},
            ],
        },
    },
    {
        "key": "serverstats",
        "name": "ServerStats",
        "client_id": "458276816071950337",
        "permissions": "1166352",
        "categories": ["stats", "analytics"],
        "keywords": [
            "stats", "member count", "counter", "channel counter", "analytics", "bots count",
            "boost count", "server info",
        ],
        "summary": "Creates locked voice-channel counters displaying live Member, Bot, and Boost counts.",
        "starter_commands": ["/setup", "/counter add", "/info"],
        "blueprint": {
            "category": "📊 Server Stats",
            "role": "Server Stats",
            "channels": [
                {"name": "stats-config", "topic": "Admin configuration for live ServerStats counters.", "staff_only": True},
            ],
        },
    },
    {
        "key": "apollo",
        "name": "Apollo",
        "client_id": "475744554910351370",
        "permissions": "2147601472",
        "categories": ["events", "esports_lfg", "scheduling"],
        "keywords": [
            "scrim", "scrims", "tournament", "tourney", "match", "event", "schedule",
            "signup", "lfg", "customs", "team", "roster", "valorant", "cs2", "esports",
        ],
        "summary": "RSVP Event & Scrim scheduler — players click Accept/Tentative/Decline with auto DM reminders.",
        "starter_commands": ["/event", "/recurring", "/signup"],
        "blueprint": {
            "category": "⚔️ Tournaments & Scrims",
            "role": "Scrim Coordinator",
            "channels": [
                {"name": "scrim-signups", "topic": "Sign up for Valorant / CS2 customs, tournaments, and community events.", "read_only_for_members": False},
            ],
            "voice_channels": ["⚔️ Scrim Lobby A", "⚔️ Scrim Lobby B"],
        },
    },
    {
        "key": "disboard",
        "name": "DISBOARD",
        "client_id": "302050872383242240",
        "permissions": "2147551296",
        "categories": ["growth", "listing"],
        "keywords": [
            "bump", "grow server", "advertise", "new members", "public listing", "disboard", "promo",
        ],
        "summary": "Server discovery listing & `/bump` reminders to bring new gamers into the community.",
        "starter_commands": ["/bump", "/invite"],
        "blueprint": {
            "category": "📣 Growth & Bump",
            "role": "Server Bumper",
            "channels": [
                {"name": "bump-server", "topic": "Run /bump every 2 hours to promote the server on DISBOARD!", "read_only_for_members": False},
            ],
        },
    },
    {
        "key": "dank-memer",
        "name": "Dank Memer",
        "client_id": "270904126974590976",
        "permissions": "412317240384",
        "categories": ["economy", "fun", "minigames"],
        "keywords": [
            "economy", "minigame", "minigames", "memes", "rob", "work", "fish", "heist",
            "fun", "currency", "games", "gamble",
        ],
        "summary": "Popular Discord economy, heists, meme commands, and minigames for active chat hangout.",
        "starter_commands": ["/beg", "/work", "/meme", "/daily"],
        "blueprint": {
            "category": "🎮 Bot Arcade & Fun",
            "role": "Arcade Player",
            "channels": [
                {"name": "bot-games", "topic": "Play Dank Memer, Tillu predictions (!predict), and mini-games here!", "read_only_for_members": False},
            ],
        },
    },
    {
        "key": "suggestionbot",
        "name": "SuggestionBot",
        "client_id": "493922624467599360",
        "permissions": "2147601472",
        "categories": ["suggestions_polls", "feedback"],
        "keywords": [
            "suggestion", "suggestions", "feedback", "feature request", "vote", "ideas", "voting",
        ],
        "summary": "Structured suggestion voting & staff review workflow with Approved/Denied status tracking.",
        "starter_commands": ["/suggest", "/approve", "/deny"],
        "blueprint": {
            "category": "💡 Community Feedback",
            "role": "Suggestion Reviewer",
            "channels": [
                {"name": "community-suggestions", "topic": "Submit ideas & vote on community/stream improvements.", "read_only_for_members": False},
            ],
        },
    },
]

# Capabilities Tillu ALREADY handles natively (so Tillu won't push redundant external bots unnecessarily)
TILLU_NATIVE_CAPABILITIES = {
    "polls": "Native `/poll <question> | <opt1> | <opt2>` & `!poll` interactive button polls",
    "xp": "Native `!rank` & `!topviewers` chat + VC XP leveling system",
    "predictions": "Native `!predict` / `!bet` / `!coins` stream prediction economy",
    "moderation": "Native Discord moderation & `#update-tillu` AI auto-mod rules",
    "tts": "Native `/tts` & `!joinvc` / `!speak` Edge-TTS voice co-host",
    "youtube": "Native `/livetiming` real-time YouTube stream tracker",
    "memes": "Native adaptive meme vault (`/meme`, `/learnmeme`, `!roast`)",
}


def build_oauth_invite_url(client_id: str, permissions: str = "268823670") -> str:
    return (
        f"https://discord.com/oauth2/authorize"
        f"?client_id={client_id}&scope=bot%20applications.commands&permissions={permissions}"
    )


def find_catalog_bot(query: str) -> Optional[Dict[str, Any]]:
    """Lookup a curated bot entry by key or name."""
    clean = re.sub(r'[^a-z0-9]', '', (query or "").lower())
    if not clean:
        return None
    for b in BOT_CAPABILITY_CATALOG:
        if clean == re.sub(r'[^a-z0-9]', '', b["key"]) or clean in re.sub(r'[^a-z0-9]', '', b["name"].lower()):
            return b
    return None


def analyze_operator_bot_need(
    need_text: str,
    installed_bot_names: Optional[List[str]] = None,
    existing_channel_names: Optional[List[str]] = None,
    existing_role_names: Optional[List[str]] = None,
    llm_analyzer_fn: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """
    Analyzes what bot type an admin/operator needs against the live server state.
    Returns a structured analysis dictionary with:
      - detected_needs: list of matched functional areas
      - recommendations: ranked list of bot entries (with already_installed flag & invite_url)
      - native_tillu_options: Tillu built-in alternatives/additions
      - blueprint: merged channels/voice/roles to provision in Discord
      - ai_rationale: concise operator rationale
    """
    raw = (need_text or "").strip()
    q_low = raw.lower()
    installed_low = [b.lower().strip() for b in (installed_bot_names or [])]
    channels_low = {c.lower().strip() for c in (existing_channel_names or [])}
    roles_low = {r.lower().strip() for r in (existing_role_names or [])}

    scored: List[Tuple[int, Dict[str, Any], List[str]]] = []
    for bot_entry in BOT_CAPABILITY_CATALOG:
        score = 0
        matched_terms = []
        for kw in bot_entry["keywords"]:
            if kw in q_low:
                # Longer multi-word phrase matches count higher
                pts = 3 if " " in kw else 2
                score += pts
                matched_terms.append(kw)
        for cat in bot_entry["categories"]:
            cat_clean = cat.replace("_", " ")
            if cat_clean in q_low or cat in q_low:
                score += 2
                matched_terms.append(cat_clean)
        if bot_entry["name"].lower() in q_low or bot_entry["key"] in q_low:
            score += 5
            matched_terms.append(bot_entry["name"])

        if score > 0:
            scored.append((score, bot_entry, sorted(set(matched_terms))))

    # Optional LLM refinement when query is vague or complex
    ai_rationale = ""
    if llm_analyzer_fn:
        catalog_summary = ", ".join(f"{b['key']} ({', '.join(b['categories'])})" for b in BOT_CAPABILITY_CATALOG)
        prompt = (
            f"Admin/Operator Bot Need: \"{raw}\"\n"
            f"Already Installed Bots: {installed_bot_names or ['None']}\n"
            f"Available Catalog Keys: {catalog_summary}\n"
            f"Return STRICT JSON ONLY:\n"
            f'{{"recommended_keys": ["<key1>", "<key2>"], "operator_rationale": "<1 concise sentence explaining why>", "custom_channel_name": "<kebab-case-or-null>", "auto_mod_keyword": "<optional-keyword-or-null>"}}'
        )
        try:
            llm_out = llm_analyzer_fn(prompt) or ""
            m = re.search(r'\{[\s\S]*?\}', llm_out)
            if m:
                parsed = json.loads(m.group(0))
                ai_rationale = str(parsed.get("operator_rationale", "")).strip()
                for idx, rk in enumerate(parsed.get("recommended_keys", [])[:3]):
                    entry = find_catalog_bot(str(rk))
                    if entry:
                        boost = 4 - idx
                        existing_idx = next((i for i, item in enumerate(scored) if item[1]["key"] == entry["key"]), None)
                        if existing_idx is not None:
                            old_s, old_b, old_m = scored[existing_idx]
                            scored[existing_idx] = (old_s + boost, old_b, old_m)
                        else:
                            scored.append((boost, entry, ["ai-recommended"]))
        except Exception as e:
            logger.debug(f"[BotNeedAnalyzer LLM] Parse notice: {e}")

    # Default fallback if nothing matched (e.g. "admin needs a general management bot")
    if not scored:
        fallback_entries = [b for b in BOT_CAPABILITY_CATALOG if b["key"] in ("carl-bot", "dyno", "sapphire")]
        for b in fallback_entries:
            scored.append((1, b, ["general server management"]))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_scored = scored[:3]

    recommendations = []
    merged_channels: List[Dict[str, Any]] = []
    merged_vcs: List[str] = []
    seen_ch_names = set()
    primary_category = top_scored[0][1]["blueprint"]["category"]
    primary_role = top_scored[0][1]["blueprint"]["role"]

    for score, entry, matched in top_scored:
        entry_name_low = entry["name"].lower()
        is_installed = any(
            entry_name_low in ib or entry["key"].replace("-", "") in ib.replace("-", "")
            for ib in installed_low
        )
        recommendations.append({
            "key": entry["key"],
            "name": entry["name"],
            "client_id": entry["client_id"],
            "permissions": entry["permissions"],
            "invite_url": build_oauth_invite_url(entry["client_id"], entry["permissions"]),
            "summary": entry["summary"],
            "matched_needs": matched,
            "score": score,
            "already_installed": is_installed,
            "starter_commands": entry["starter_commands"],
            "categories": entry["categories"],
        })
        if len(merged_channels) < 4:
            for ch in entry["blueprint"].get("channels", []):
                cname = ch["name"].lower()
                if cname not in seen_ch_names:
                    seen_ch_names.add(cname)
                    ch_copy = dict(ch)
                    ch_copy["exists_in_guild"] = any(cname == ec or cname in ec for ec in channels_low)
                    merged_channels.append(ch_copy)
            for vc in entry["blueprint"].get("voice_channels", []):
                if vc not in merged_vcs:
                    merged_vcs.append(vc)

    native_matches = []
    if any(w in q_low for w in ["poll", "vote", "voting"]):
        native_matches.append(TILLU_NATIVE_CAPABILITIES["polls"])
    if any(w in q_low for w in ["level", "xp", "rank", "leaderboard"]):
        native_matches.append(TILLU_NATIVE_CAPABILITIES["xp"])
    if any(w in q_low for w in ["prediction", "bet", "coins", "economy"]):
        native_matches.append(TILLU_NATIVE_CAPABILITIES["predictions"])
    if any(w in q_low for w in ["automod", "mod", "filter", "spam", "moderation", "rule"]):
        native_matches.append(TILLU_NATIVE_CAPABILITIES["moderation"])
    if any(w in q_low for w in ["tts", "voice", "speak", "vc"]):
        native_matches.append(TILLU_NATIVE_CAPABILITIES["tts"])

    return {
        "query": raw,
        "recommendations": recommendations,
        "native_tillu_options": native_matches,
        "ai_rationale": ai_rationale or recommendations[0]["summary"],
        "blueprint": {
            "category": primary_category,
            "role": primary_role,
            "role_exists": primary_role.lower() in roles_low,
            "channels": merged_channels,
            "voice_channels": merged_vcs,
        },
    }


async def apply_bot_blueprint_to_guild(
    guild: discord.Guild,
    analysis: Dict[str, Any],
    author: Optional[discord.abc.User] = None,
) -> Tuple[bool, str]:
    """
    Creates the analyzed category, text/voice channels, and bot role directly in Discord
    without duplicating already-existing items, then posts an operator setup guide.
    """
    if not guild:
        return False, "No Discord guild provided."

    me = guild.me
    if me and not (me.guild_permissions.manage_channels or me.guild_permissions.administrator):
        return False, "Bot lacks `Manage Channels` permission to provision server setup."

    bp = analysis.get("blueprint", {})
    cat_name = bp.get("category", "🤖 Bot Setup")
    role_name = bp.get("role", "Bot Operator")
    actor_name = getattr(author, "name", "Admin")

    created_items: List[str] = []
    reused_items: List[str] = []
    errors: List[str] = []

    # 1. Role creation (if manageable and missing)
    created_role = discord.utils.find(lambda r: r.name.lower() == role_name.lower(), guild.roles)
    if not created_role and me and (me.guild_permissions.manage_roles or me.guild_permissions.administrator):
        try:
            created_role = await guild.create_role(
                name=role_name,
                color=discord.Color.blurple(),
                mentionable=False,
                reason=f"Provisioned by Tillu Bot Analyzer for {actor_name}",
            )
            created_items.append(f"Role `{created_role.name}`")
        except Exception as re_err:
            errors.append(f"Role error: {re_err}")
    elif created_role:
        reused_items.append(f"Role `{created_role.name}`")

    # 2. Category creation/reuse
    clean_cat_alnum = re.sub(r'[^a-z0-9]', '', cat_name.lower())
    target_cat = discord.utils.find(
        lambda c: re.sub(r'[^a-z0-9]', '', c.name.lower()) == clean_cat_alnum,
        guild.categories,
    )
    if not target_cat:
        try:
            target_cat = await guild.create_category(
                name=cat_name,
                reason=f"Provisioned by Tillu Bot Analyzer for {actor_name}",
            )
            created_items.append(f"Category **{target_cat.name}**")
        except Exception as ce:
            errors.append(f"Category error: {ce}")
    else:
        reused_items.append(f"Category **{target_cat.name}**")

    # 3. Channels
    staff_roles = [
        r for r in guild.roles
        if any(k in r.name.lower() for k in ["admin", "owner", "mod", "moderator", "staff"])
    ]
    first_text_channel = None
    for ch_spec in bp.get("channels", []):
        cname = ch_spec["name"].lower()
        existing = discord.utils.find(lambda c: cname in c.name.lower() or c.name.lower() == cname, guild.text_channels)
        if existing:
            reused_items.append(existing.mention)
            if not first_text_channel:
                first_text_channel = existing
            continue

        overwrites = {}
        if ch_spec.get("staff_only"):
            overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=False, send_messages=False)
            if me:
                overwrites[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)
            for sr in staff_roles:
                overwrites[sr] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        elif ch_spec.get("read_only_for_members"):
            overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=True, send_messages=False)
            if me:
                overwrites[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)
            for sr in staff_roles:
                overwrites[sr] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        try:
            new_ch = await guild.create_text_channel(
                name=cname,
                category=target_cat,
                topic=ch_spec.get("topic", ""),
                overwrites=overwrites if overwrites else None,
                reason=f"Provisioned by Tillu Bot Analyzer for {actor_name}",
            )
            created_items.append(new_ch.mention)
            if not first_text_channel:
                first_text_channel = new_ch
        except Exception as che:
            errors.append(f"#{cname}: {che}")

    for vc_name in bp.get("voice_channels", []):
        existing_vc = discord.utils.find(lambda c: vc_name.lower() in c.name.lower(), guild.voice_channels)
        if existing_vc:
            reused_items.append(f"VC `{existing_vc.name}`")
            continue
        try:
            new_vc = await guild.create_voice_channel(
                name=vc_name,
                category=target_cat,
                reason=f"Provisioned by Tillu Bot Analyzer for {actor_name}",
            )
            created_items.append(f"🔊 `{new_vc.name}`")
        except Exception as vce:
            errors.append(f"VC {vc_name}: {vce}")

    # Post setup instructions into first created/matched channel (if non-empty)
    top_rec = (analysis.get("recommendations") or [{}])[0]
    if first_text_channel and top_rec:
        try:
            cmds = ", ".join(f"`{c}`" for c in top_rec.get("starter_commands", []))
            guide = discord.Embed(
                title=f"🛠️ Operator Bot Setup Ready: {top_rec.get('name', 'Bot')}",
                description=(
                    f"**Need:** {analysis.get('query', '')}\n"
                    f"**Status:** {'Already in server ✅' if top_rec.get('already_installed') else 'Use the Add Bot button to authorize in Discord 👇'}\n"
                    f"**Starter Commands:** {cmds or 'See bot dashboard'}"
                ),
                color=0x2ECC71,
            )
            await first_text_channel.send(embed=guide)
        except Exception:
            pass

    parts = []
    if created_items:
        parts.append(f"✅ **Created in Discord:** {', '.join(created_items)}")
    if reused_items:
        parts.append(f"♻️ **Already Existed (Linked):** {', '.join(reused_items)}")
    if errors:
        parts.append(f"⚠️ **Warnings:** {'; '.join(errors)}")
    return bool(created_items or reused_items), "\n".join(parts) if parts else "No changes made."


def build_bot_need_embed_and_view(
    guild: discord.Guild,
    author: discord.abc.User,
    analysis: Dict[str, Any],
    is_privileged_fn: Optional[Callable] = None,
    provisioned_summary: str = "",
) -> Tuple[discord.Embed, discord.ui.View]:
    """Builds the rich Discord Embed + 1-click OAuth2 invite buttons + Auto-Provision button."""
    recs = analysis.get("recommendations", [])
    top = recs[0] if recs else {}

    embed = discord.Embed(
        title=f"🤖 Tillu Bot Analyzer — {top.get('name', 'Custom Recommendation')}",
        description=(
            f"**Operator Requirement:** {analysis.get('query')}\n"
            f"**Diagnosis:** {analysis.get('ai_rationale')}"
        ),
        color=0x5865F2,
        timestamp=discord.utils.utcnow(),
    )

    for idx, r in enumerate(recs[:3], start=1):
        status_tag = "✅ **Already in Server**" if r["already_installed"] else "➕ **Ready to Add**"
        cmds = ", ".join(f"`{c}`" for c in r["starter_commands"][:3])
        val = (
            f"{status_tag} • App ID: `{r['client_id']}`\n"
            f"• Why: {r['summary']}\n"
            f"• Key Commands: {cmds}"
        )
        embed.add_field(name=f"#{idx} {r['name']} ({', '.join(r['matched_needs'][:3])})", value=val[:1024], inline=False)

    if analysis.get("native_tillu_options"):
        embed.add_field(
            name="⚡ Already Built into Tillu",
            value="\n".join(f"• {item}" for item in analysis["native_tillu_options"]),
            inline=False,
        )

    bp = analysis.get("blueprint", {})
    ch_preview = ", ".join(f"`#{c['name']}`{' (exists)' if c.get('exists_in_guild') else ''}" for c in bp.get("channels", []))
    vc_preview = ", ".join(f"`{v}`" for v in bp.get("voice_channels", []))
    plan_lines = [
        f"• **Category:** `{bp.get('category', 'Bot Setup')}`",
        f"• **Role:** `{bp.get('role', 'Bot Operator')}`",
    ]
    if ch_preview:
        plan_lines.append(f"• **Channels:** {ch_preview}")
    if vc_preview:
        plan_lines.append(f"• **Voice:** {vc_preview}")
    embed.add_field(name="🏗️ Discord Provisioning Plan", value="\n".join(plan_lines), inline=False)

    if provisioned_summary:
        embed.add_field(name="✅ Server Setup Applied", value=provisioned_summary[:1024], inline=False)

    embed.set_footer(text=f"Requested by {getattr(author, 'display_name', getattr(author, 'name', 'Admin'))} • Discord requires 1-click OAuth2 approval for external bots")

    class BotNeedResultView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=600)
            for idx, r in enumerate(recs[:2]):
                lbl = f"🔄 Re-Auth {r['name']}" if r["already_installed"] else f"➕ Add {r['name']} to Discord"
                self.add_item(discord.ui.Button(label=lbl[:80], url=r["invite_url"], style=discord.ButtonStyle.link, row=0))

        @discord.ui.button(label="⚙️ Provision Channels & Role in Discord", style=discord.ButtonStyle.success, row=1)
        async def provision_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
            allowed = is_privileged_fn(interaction.user, interaction.guild) if is_privileged_fn else (
                interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_guild
            )
            if not allowed:
                await interaction.response.send_message("🚫 Sirf Server Owner, Admins aur Moderators hi setup apply kar sakte hain!", ephemeral=True)
                return
            await interaction.response.defer(ephemeral=False)
            ok, summary = await apply_bot_blueprint_to_guild(interaction.guild, analysis, interaction.user)
            button.disabled = True
            button.label = "✅ Provisioned in Discord"
            new_embed = interaction.message.embeds[0] if interaction.message.embeds else embed
            new_embed.add_field(name="✅ Discord Setup Result", value=summary[:1024], inline=False)
            await interaction.message.edit(embed=new_embed, view=self)
            await interaction.followup.send(f"🛠️ **Provisioning Complete!**\n{summary}", ephemeral=True)

    return embed, BotNeedResultView()
