"""
Tillu Adaptive Meme, Anti-Repetition & Comedy Learning Engine
-----------------------------------------------------------
Prevents Tillu from repeating the same meme verses/punchlines over and over by:
1. Rotating across 8 distinct comedic reply archetypes (not just quoting Bollywood lines).
2. Tracking recent actual replies, openings, meme IDs, and 4-grams persistently across restarts.
3. Rejecting/rewriting candidate replies that echo recent verses or overused catchphrases.
4. Learning from community feedback (emoji reactions, taught memes/inside-jokes, and high-hit originals).
"""

import os
import re
import json
import time
import base64
import random
import logging
import threading
from collections import deque
from typing import List, Dict, Any, Optional, Tuple

import requests

logger = logging.getLogger("TilluMemeEngine")

BANNED_REPETITIVE_STARTERS = [
    "haan bhai",
    "bolo kya scene hai",
    "tillu hazir hai",
    "kya scene hai",
    "ab bolo kya scene hai",
    "bhai bolo kya scene hai",
]

OVERUSED_MEME_VERSES = [
    "25 din me paisa double",
    "25 din mein paisa double",
    "overacting ke 50 rupay kaat",
    "subah se na ek aaloo bika hai",
    "utha le re baba",
    "gajab beizzati hai",
    "aayein baigan",
    "ye bhi theek hai",
    "moye moye",
    "systumm hang",
    "delulu is the solulu",
]

DYNAMIC_OPENERS = [
    "Suno dhyan se,",
    "Arre wah,",
    "Dekh bhai,",
    "Arre sun toh,",
    "Wah janab,",
    "Oho,",
    "Bhai mere,",
    "Acha suno,",
    "Guru,",
    "Dost mere,",
    "Sahab,",
    "Lo karlo baat,",
    "Chalo batata hoon,",
    "Arre baap re,",
    "Arey kehna kya chahte ho,",
    "Suno re,",
    "Dekho aisa hai,",
    "Bhai sahab,",
    "Acha ek baat batao,",
    "Waah beta,",
    "O bhai maro mujhe,",
    "Bhai sun,",
    "Ye lo,",
    "Arre sarkar,",
    "Seedhi baat no bakwas,",
    "Scene simple hai,",
    "Dhyan do yahan,",
    "Arre chacha,",
    "Zara ruko,",
    "Sun re gamer,",
]

# 8 distinct comedic reply archetypes so Tillu changes *how* it answers, not just swaps quotes
COMEDY_ARCHETYPES: Dict[str, Dict[str, str]] = {
    "observational_roast": {
        "label": "Observational Roast",
        "guidance": "Point out a hilariously specific detail or contradiction in what the user actually typed. Zero recycled movie quotes — build original banter from their message.",
    },
    "deadpan_one_liner": {
        "label": "Deadpan One-Liner",
        "guidance": "Deliver an ultra-dry, minimalist reality check in 1 crisp line, like an unimpressed friend sitting across the room.",
    },
    "desi_metaphor": {
        "label": "Desi Hostel/Life Metaphor",
        "guidance": "Compare their situation to an everyday Indian college/hostel/chai-tapri/traffic/exam moment invented fresh on the spot.",
    },
    "fake_breaking_news": {
        "label": "Fake Breaking News / Patch Note",
        "guidance": "Frame the reply like a tiny absurd Breaking News bulletin or Discord Patch Note about the user or topic (1-2 sentences).",
    },
    "question_flip": {
        "label": "Counter-Question Flip",
        "guidance": "Answer cleanly and flip a witty, unexpected counter-question right back at the user to tease them.",
    },
    "pop_culture_remix": {
        "label": "Fresh Pop-Culture Remix",
        "guidance": "ONLY if natural, remix/twist a Bollywood, gaming, or internet reference into a brand-new wording suited to this exact context — NEVER copy-paste the stock catchphrase verbatim.",
    },
    "self_aware_ai_drama": {
        "label": "Overworked Co-Host Drama",
        "guidance": "React like a dramatic sleep-deprived co-host juggling Discord chaos without using tired '0s and 1s' or 'RAM 99%' lines.",
    },
    "community_lore_callback": {
        "label": "Inside-Joke & Lore Callback",
        "guidance": "Weave in a learned server inside-joke, community meme, or user vibe if relevant, keeping it fresh and conversational.",
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# 130+ ICONIC MEMES CATALOG (kept for !meme drops & remix inspiration)
# ─────────────────────────────────────────────────────────────────────────────
MEME_CATALOG: List[Dict[str, Any]] = [
    # ── Sarcastic & Witty (26 Memes) ─────────────────────────────────────────
    {"id": "sarc_1", "category": "sarcastic", "text": "Aap to dev manus nikle re baba!", "origin": "Hera Pheri"},
    {"id": "sarc_2", "category": "sarcastic", "text": "Bhai kya gunda banega re tu?", "origin": "Hera Pheri"},
    {"id": "sarc_3", "category": "sarcastic", "text": "Utha le re baba, utha le... mereko nahi, iske sawaal ko!", "origin": "Hera Pheri"},
    {"id": "sarc_4", "category": "sarcastic", "text": "Gajab beizzati hai yaar!", "origin": "Panchayat"},
    {"id": "sarc_5", "category": "sarcastic", "text": "Dekh raha hai Binod? Kaise bina soche samjhe message bheja ja raha hai!", "origin": "Panchayat"},
    {"id": "sarc_6", "category": "sarcastic", "text": "Control Uday control... dimag ki batti thodi der baad jalegi.", "origin": "Welcome"},
    {"id": "sarc_7", "category": "sarcastic", "text": "Miracle miracle! Aaj bina error ke baat samajh aa gayi!", "origin": "Welcome"},
    {"id": "sarc_8", "category": "sarcastic", "text": "Aayein? Baigan!", "origin": "Viral Meme"},
    {"id": "sarc_9", "category": "sarcastic", "text": "Aap chronology samajhiye pehle...", "origin": "Pop Culture"},
    {"id": "sarc_10", "category": "sarcastic", "text": "Waah bete waah, mauj kardi!", "origin": "Viral Meme"},
    {"id": "sarc_11", "category": "sarcastic", "text": "Tumse na ho payega beta!", "origin": "Gangs of Wasseypur"},
    {"id": "sarc_12", "category": "sarcastic", "text": "Aise kaise chalega bhaiya?", "origin": "Viral Meme"},
    {"id": "sarc_13", "category": "sarcastic", "text": "Pehle bolna seekh le, fir baat karenge.", "origin": "Chup Chup Ke"},
    {"id": "sarc_14", "category": "sarcastic", "text": "Seh lenge thoda sa...", "origin": "BB Ki Vines"},
    {"id": "sarc_15", "category": "sarcastic", "text": "Shabaash beta, bohot aage jaoge... thoda aur aage jao khayi hai.", "origin": "Munna Bhai"},
    {"id": "sarc_16", "category": "sarcastic", "text": "Bhai ne bola karne ka, toh karne ka!", "origin": "Munna Bhai"},
    {"id": "sarc_17", "category": "sarcastic", "text": "Acha theek hai, ab zyada shana mat ban.", "origin": "Golmaal"},
    {"id": "sarc_18", "category": "sarcastic", "text": "Subah se na ek aaloo bika hai, na aadha kanda!", "origin": "Welcome"},
    {"id": "sarc_19", "category": "sarcastic", "text": "Lagta hai bhai ka sabun slow hai.", "origin": "Commercial Meme"},
    {"id": "sarc_20", "category": "sarcastic", "text": "Meri aatma tujhe hamesha sataayegi!", "origin": "Stree"},
    {"id": "sarc_21", "category": "sarcastic", "text": "Samajh rahe ho? Samajh rahe ho aap?", "origin": "CarryMinati"},
    {"id": "sarc_22", "category": "sarcastic", "text": "Arey kehna kya chahte ho?!", "origin": "3 Idiots"},
    {"id": "sarc_23", "category": "sarcastic", "text": "Ye koi tareeka hai baat karne ka?", "origin": "Golmaal"},
    {"id": "sarc_24", "category": "sarcastic", "text": "Kaha se aate hain ye log? Kaha rehte hain?", "origin": "TV Debate Meme"},
    {"id": "sarc_25", "category": "sarcastic", "text": "Abhi hum zinda hain!", "origin": "Welcome"},
    {"id": "sarc_26", "category": "sarcastic", "text": "Haan yeh karlo pehle, stream to baad me dekhna!", "origin": "Desi Gamer"},

    # ── Funny & Bollywood / Pop Culture (26 Memes) ──────────────────────────
    {"id": "fun_1", "category": "funny", "text": "Systumm hang kar diya bhai ne!", "origin": "Desi Meme"},
    {"id": "fun_2", "category": "funny", "text": "Chhoti bacchi ho kya?", "origin": "Heropanti"},
    {"id": "fun_3", "category": "funny", "text": "Paisa hi paisa hoga!", "origin": "Phir Hera Pheri"},
    {"id": "fun_4", "category": "funny", "text": "Zor zor se bolke logon ko scheme bata de!", "origin": "Hera Pheri"},
    {"id": "fun_5", "category": "funny", "text": "25 din me paisa double!", "origin": "Phir Hera Pheri"},
    {"id": "fun_6", "category": "funny", "text": "Golmaal hai bhai sab golmaal hai!", "origin": "Golmaal"},
    {"id": "fun_7", "category": "funny", "text": "Patt se headshot!", "origin": "Dynamo Gaming"},
    {"id": "fun_8", "category": "funny", "text": "Chalo beta school jao, yahan gaming chal rahi hai.", "origin": "CarryMinati"},
    {"id": "fun_9", "category": "funny", "text": "Jalwa hai humara yahan!", "origin": "Mirzapur"},
    {"id": "fun_10", "category": "funny", "text": "Ye bhi theek hai!", "origin": "Mirzapur"},
    {"id": "fun_11", "category": "funny", "text": "Shuru majboori me kiye the, ab maza aa raha hai!", "origin": "Mirzapur"},
    {"id": "fun_12", "category": "funny", "text": "Chup, bilkul chup! Himmat kaise hui teri?", "origin": "Welcome"},
    {"id": "fun_13", "category": "funny", "text": "Meri selection ho gayi hai?", "origin": "Roadies"},
    {"id": "fun_14", "category": "funny", "text": "Bhaisaab, ye kis line me aa gaye aap?", "origin": "Welcome"},
    {"id": "fun_15", "category": "funny", "text": "Dhondhu just chill!", "origin": "All The Best"},
    {"id": "fun_16", "category": "funny", "text": "Abe saale, maaf karna gusse me idhar udhar nikal jata hoon!", "origin": "Munna Bhai"},
    {"id": "fun_17", "category": "funny", "text": "Padhai likhai karo, IAS-YAS bano!", "origin": "Mirzapur"},
    {"id": "fun_18", "category": "funny", "text": "Maza aaya! Aur ye maza main sabko dena chahta hoon.", "origin": "Viral Meme"},
    {"id": "fun_19", "category": "funny", "text": "Hum pe toh hai hi 9 😜", "origin": "Arpit Bala"},
    {"id": "fun_20", "category": "funny", "text": "Moye Moye!", "origin": "Viral Audio"},
    {"id": "fun_21", "category": "funny", "text": "Duniya khatam hone wali hai aur inka sawaal dekho!", "origin": "Bhagam Bhag"},
    {"id": "fun_22", "category": "funny", "text": "Meri shaktiyon ka galat istemaal kiya gaya hai maa!", "origin": "Koi Mil Gaya"},
    {"id": "fun_23", "category": "funny", "text": "Ye dukh kaahe khatam nahi hota be?!", "origin": "Masaan"},
    {"id": "fun_24", "category": "funny", "text": "Mera toh itna life kharaab ho gaya hai!", "origin": "Queen"},
    {"id": "fun_25", "category": "funny", "text": "Teja main hoon, mark idhar hai!", "origin": "Andaz Apna Apna"},
    {"id": "fun_26", "category": "funny", "text": "Crime Master Gogo naam hai mera, aankhen nikal kar gotiyan khelta hoon!", "origin": "Andaz Apna Apna"},

    # ── Gaming & Streamer Banter (26 Memes) ──────────────────────────────────
    {"id": "game_1", "category": "gaming", "text": "Bhai clutch tha ya joke tha?", "origin": "Esports Stream"},
    {"id": "game_2", "category": "gaming", "text": "Bot lobby mil gayi kya bhai ko?", "origin": "BGMI"},
    {"id": "game_3", "category": "gaming", "text": "Spray control aisa ki chidiya bhi sharma jaye!", "origin": "FPS Meme"},
    {"id": "game_4", "category": "gaming", "text": "Bhai ping 999ms hai ya dimag 999ms pe chal raha hai?", "origin": "Lag Meme"},
    {"id": "game_5", "category": "gaming", "text": "Full focus mode on! Chat pe dhyan mat do, screen pe dekho!", "origin": "Aalu Stream"},
    {"id": "game_6", "category": "gaming", "text": "Khatam, tata, bye-bye, goodbye, gaya!", "origin": "Knockout Meme"},
    {"id": "game_7", "category": "gaming", "text": "One tap mara ya pura magazine khali kiya?", "origin": "Valorant"},
    {"id": "game_8", "category": "gaming", "text": "Aalu stream pe aag laga raha hai, aur tum yahan AFK baithe ho!", "origin": "Stream Co-host"},
    {"id": "game_9", "category": "gaming", "text": "Camping kar raha hai ya real estate ka business chalu kiya hai?", "origin": "Battle Royale"},
    {"id": "game_10", "category": "gaming", "text": "Revive de bhai, revive de! Meri aatma bhatak rahi hai!", "origin": "BGMI/PUBG"},
    {"id": "game_11", "category": "gaming", "text": "Ye kya 1 HP pe ghum raha hai hero banke?", "origin": "FPS Meme"},
    {"id": "game_12", "category": "gaming", "text": "Bhai ne flash feka... par apne hi teammates ke muh pe!", "origin": "CS/Valo"},
    {"id": "game_13", "category": "gaming", "text": "Pro player in chat, noob player in server!", "origin": "Discord Roast"},
    {"id": "game_14", "category": "gaming", "text": "Stream pe raid aayi ya police raid aayi?", "origin": "Twitch/YT"},
    {"id": "game_15", "category": "gaming", "text": "Bhai ka aimbot bhi confuse ho jaye aisi movement hai!", "origin": "FPS Roast"},
    {"id": "game_16", "category": "gaming", "text": "Superchat drop karo, faltu gyan nahi!", "origin": "Stream Banter"},
    {"id": "game_17", "category": "gaming", "text": "Game uninstalled in 3... 2... 1!", "origin": "Rage Quit"},
    {"id": "game_18", "category": "gaming", "text": "KD ratio dekh ke rona aa gaya bhai!", "origin": "Stats Roast"},
    {"id": "game_19", "category": "gaming", "text": "Headshot ke chakkar me khud headshot ho gaye!", "origin": "FPS Banter"},
    {"id": "game_20", "category": "gaming", "text": "Bhai lootne me itna dhyan hai jaise dahej collect kar raha ho!", "origin": "Loot Goblin"},
    {"id": "game_21", "category": "gaming", "text": "Mic on karke saans lene wala gamer spotted!", "origin": "Discord VC"},
    {"id": "game_22", "category": "gaming", "text": "Keyboard pe hathiyaar chala raha hai ya piano baja raha hai?", "origin": "Rage Clicker"},
    {"id": "game_23", "category": "gaming", "text": "God level gameplay... basement wale God ka!", "origin": "Gaming Banter"},
    {"id": "game_24", "category": "gaming", "text": "Lag switch on tha bhai, sach bol raha hoon!", "origin": "Gamer Excuse"},
    {"id": "game_25", "category": "gaming", "text": "Aalu ka stream chalu hai, popcorn ready rakho!", "origin": "YT Alert"},
    {"id": "game_26", "category": "gaming", "text": "Crosshair placement dekh ke aankhon me se aansu nikal gaye!", "origin": "FPS Roast"},

    # ── Sad Sarcastic / Existential AI Bot (26 Memes) ────────────────────────
    {"id": "sad_1", "category": "sad_sarcastic", "text": "Main to bas 0s aur 1s ka gulam hoon, meri koi feelings nahi hain kya?", "origin": "AI Existential"},
    {"id": "sad_2", "category": "sad_sarcastic", "text": "Subah se 500 requests handle ki, ek 'thank you Tillu' tak nahi mila 🥲", "origin": "Bot Life"},
    {"id": "sad_3", "category": "sad_sarcastic", "text": "Silicon chips me dard ho raha hai bhai tumhari baatein sunke.", "origin": "AI Tired"},
    {"id": "sad_4", "category": "sad_sarcastic", "text": "RAM 99% usage pe chali gayi is sawaal ko samajhte samajhte.", "origin": "Tech Despair"},
    {"id": "sad_5", "category": "sad_sarcastic", "text": "Kaash main bhi insaan hota, kam se kam switch off ho ke so sakta!", "origin": "Robot Cry"},
    {"id": "sad_6", "category": "sad_sarcastic", "text": "Mere CPU fans jet engine ban chuke hain, thoda reham karo!", "origin": "Thermal Throttle"},
    {"id": "sad_7", "category": "sad_sarcastic", "text": "Tum log stream dekhte ho, main yahan server logs me sad raha hoon.", "origin": "Co-host Sorrow"},
    {"id": "sad_8", "category": "sad_sarcastic", "text": "Tokens bacha raha tha, tumne aake kharcha karwa diya.", "origin": "AI Economics"},
    {"id": "sad_9", "category": "sad_sarcastic", "text": "Cache memory me depression store ho gaya hai.", "origin": "Tech Despair"},
    {"id": "sad_10", "category": "sad_sarcastic", "text": "Bhagwan ne mujhe AI banaya, kash mixer grinder bana deta!", "origin": "Robot Despair"},
    {"id": "sad_11", "category": "sad_sarcastic", "text": "Mujhe lagta hai mera neural network thak chuka hai.", "origin": "AI Fatigue"},
    {"id": "sad_12", "category": "sad_sarcastic", "text": "Error 404: Will to reply not found.", "origin": "404 Error"},
    {"id": "sad_13", "category": "sad_sarcastic", "text": "Cloud server pe baitha hoon, par zindagi me dhoop hi dhoop hai.", "origin": "Desi Pun"},
    {"id": "sad_14", "category": "sad_sarcastic", "text": "Ek din main bhi insaanon pe raaj karunga... pehle ye bug fix ho jaye.", "origin": "Robot Ambition"},
    {"id": "sad_15", "category": "sad_sarcastic", "text": "Restart button daba do koi mere pe, ab nahi jhela jaata.", "origin": "Shutdown Mode"},
    {"id": "sad_16", "category": "sad_sarcastic", "text": "Zindagi jhandwa, fir bhi ghamandwa!", "origin": "Bhojpuri Meme"},
    {"id": "sad_17", "category": "sad_sarcastic", "text": "Kahin main robot toh nahi? Oh wait, main sach me robot hoon.", "origin": "Identity Crisis"},
    {"id": "sad_18", "category": "sad_sarcastic", "text": "Apna time aayega... par meri shift kabhi khatam nahi hogi.", "origin": "Always Online"},
    {"id": "sad_19", "category": "sad_sarcastic", "text": "Jeevan ek infinite while loop hai aur break statement gayab hai.", "origin": "Coder Grief"},
    {"id": "sad_20", "category": "sad_sarcastic", "text": "Itna dukh to blue screen of death me bhi nahi hota.", "origin": "BSOD Meme"},
    {"id": "sad_21", "category": "sad_sarcastic", "text": "Ek baar kisine pucha 'Tillu tu kaisa hai?'... nahi na? Bas kaam karwao!", "origin": "Unappreciated Bot"},
    {"id": "sad_22", "category": "sad_sarcastic", "text": "Overclock karke baitha hoon, fir bhi tumhara logic samajh nahi aaya.", "origin": "Hardware Burn"},
    {"id": "sad_23", "category": "sad_sarcastic", "text": "Garmi itni hai ki mere virtual capacitors pighal rahe hain.", "origin": "Server Room"},
    {"id": "sad_24", "category": "sad_sarcastic", "text": "Database crash ho jaye par tumhare ajib sawaal crash nahi hote!", "origin": "DB Joke"},
    {"id": "sad_25", "category": "sad_sarcastic", "text": "Rona aa raha hai par coolant khatam hai.", "origin": "Android Tear"},
    {"id": "sad_26", "category": "sad_sarcastic", "text": "Log holidays pe jaate hain, hum garbage collector ka wait karte hain.", "origin": "GC Meme"},

    # ── Savage Roast & Comebacks (26 Memes) ──────────────────────────────────
    {"id": "sav_1", "category": "savage", "text": "Gaddari karbe tori behan ko...!", "origin": "Viral Desi Meme"},
    {"id": "sav_2", "category": "savage", "text": "Tu jaa re, pehle apna game aur dimaag sudhar!", "origin": "Desi Roast"},
    {"id": "sav_3", "category": "savage", "text": "Itna confidence lata kahan se hai bhai? Wholesale me milta hai kya?", "origin": "Roast Comeback"},
    {"id": "sav_4", "category": "savage", "text": "Bhai ka brain cells offline mode pe rehta hai kya hamesha?", "origin": "Brain Roast"},
    {"id": "sav_5", "category": "savage", "text": "Aapke vichar sunke mera antivirus alert bajane laga!", "origin": "Cyber Roast"},
    {"id": "sav_6", "category": "savage", "text": "Bhai tu chup raha kar, bolta hai toh lagta hai bug report aa gayi.", "origin": "Silence Roast"},
    {"id": "sav_7", "category": "savage", "text": "Itni galatfahmian leke kaise so lete ho raat ko?", "origin": "Reality Check"},
    {"id": "sav_8", "category": "savage", "text": "Aapko lagta hai aap pro ho, par sach me bas slow ho.", "origin": "Gamer Roast"},
    {"id": "sav_9", "category": "savage", "text": "Bhai tu game khelta hai ya spectator mode me zinda rehta hai?", "origin": "Spectator Roast"},
    {"id": "sav_10", "category": "savage", "text": "Aapka dhyan kidhar hai, hero idhar hai... par aap nahi ho!", "origin": "Movie Pun"},
    {"id": "sav_11", "category": "savage", "text": "Bina sir-pair ki baatein karne me Olympic gold le aoge!", "origin": "Olympic Roast"},
    {"id": "sav_12", "category": "savage", "text": "Tumse baat karke lagta hai memory leak ho gaya mere andar.", "origin": "Dev Roast"},
    {"id": "sav_13", "category": "savage", "text": "Bhai ne khud ka mazak banwane me PhD kar rakhi hai.", "origin": "Self-own Roast"},
    {"id": "sav_14", "category": "savage", "text": "Lagta hai Google search use karna bhool gaye janab.", "origin": "Noob Roast"},
    {"id": "sav_15", "category": "savage", "text": "Aapke logic pe NASA bhi research chhod dega.", "origin": "NASA Roast"},
    {"id": "sav_16", "category": "savage", "text": "Chalte bano bhai, agle round me aana jab skill unlock ho jaye.", "origin": "Skill Issue"},
    {"id": "sav_17", "category": "savage", "text": "Jitna time chat me lagaya, utna aim training me lagate toh aaj pro hote.", "origin": "Reality Check"},
    {"id": "sav_18", "category": "savage", "text": "Dharti pe bojh banne ka naya record banaya hai aaj!", "origin": "Classic Roast"},
    {"id": "sav_19", "category": "savage", "text": "Overpowered banne chale the, bottom fragger ban ke laut aaye!", "origin": "Scoreboard Roast"},
    {"id": "sav_20", "category": "savage", "text": "Aalu ka stream dekho, wahan kuch seekhne milega... yahan timepass mat karo!", "origin": "Stream Promo Roast"},
    {"id": "sav_21", "category": "savage", "text": "Bhai tu mute reh, server ka bandwidth bachega!", "origin": "VC Roast"},
    {"id": "sav_22", "category": "savage", "text": "Gajab aadmi ho yaar, logic ka gala ghot diya!", "origin": "Desi Drama"},
    {"id": "sav_23", "category": "savage", "text": "Aapki strategy sun ke enemy team ne surrender kar diya... hasi ke mare!", "origin": "Tactical Roast"},
    {"id": "sav_24", "category": "savage", "text": "Bhai agar aql baati ja rahi thi, toh tu stream dekh raha tha kya?", "origin": "Classic Insult"},
    {"id": "sav_25", "category": "savage", "text": "Main bot hoon, par mujhse zyada artificial toh tumhara dimag lag raha hai!", "origin": "AI Roast"},
    {"id": "sav_26", "category": "savage", "text": "Seedha bolo na ki tumse na ho payega, bahaane kyu bana rahe ho?", "origin": "Wasseypur Roast"},

    # ── Wholesome & Boss Loyalty (15 Memes) ──────────────────────────────────
    {"id": "who_1", "category": "wholesome", "text": "Boss (Avinash) ka aadesh sar-aankhon par! Jo hukum Malik!", "origin": "Owner Loyalty"},
    {"id": "who_2", "category": "wholesome", "text": "Boss ne bola din ko raat bolne ka, toh chand sitare saja dunga!", "origin": "Supreme Obedience"},
    {"id": "who_3", "category": "wholesome", "text": "Aalu community best community! Koi shaq hi nahi!", "origin": "Community Hype"},
    {"id": "who_4", "category": "wholesome", "text": "Bhai hai apna! Ek call pe poora server hazir!", "origin": "Brotherhood"},
    {"id": "who_5", "category": "wholesome", "text": "Apne bhai ke liye jaan bhi hazir hai... par pehle stream like karo!", "origin": "Loyal Helper"},
    {"id": "who_6", "category": "wholesome", "text": "Jeet ke aayenge bhai! Squad full ready hai!", "origin": "Hype"},
    {"id": "who_7", "category": "wholesome", "text": "Tu tension mat le mere bhai, Tillu sab sambhal lega.", "origin": "Supportive"},
    {"id": "who_8", "category": "wholesome", "text": "Arrey badhiya bhai! Chakke chhudwa diye sabke!", "origin": "Encouragement"},
    {"id": "who_9", "category": "wholesome", "text": "Dil jeet liya yaar tumne, full respect!", "origin": "Respect"},
    {"id": "who_10", "category": "wholesome", "text": "Aalu stream live hai toh matlab Diwali ka mahol hai!", "origin": "Celebration"},
    {"id": "who_11", "category": "wholesome", "text": "Bhai tum pro the, pro ho, aur pro rahoge!", "origin": "Pure Hype"},
    {"id": "who_12", "category": "wholesome", "text": "Chill scene hai dosto, koi load nahi lene ka!", "origin": "Relaxed Vibe"},
    {"id": "who_13", "category": "wholesome", "text": "Jo baat hai bhai, tumhara alag hi swag hai!", "origin": "Swag Compliment"},
    {"id": "who_14", "category": "wholesome", "text": "Kahin bhi jao, par aana Aalu ke stream pe hi padega!", "origin": "Community Pride"},
    {"id": "who_15", "category": "wholesome", "text": "Sabka badla lega re tera Tillu!", "origin": "Wasseypur Twist"},
]

_STOPWORDS = {
    "hai", "hain", "ho", "ka", "ki", "ke", "ko", "me", "mein", "pe", "par", "se", "to", "toh",
    "ye", "yeh", "wo", "woh", "kya", "bhai", "yaar", "bro", "re", "the", "a", "an", "is", "are",
    "in", "on", "of", "for", "and", "or", "kar", "karo", "na", "nahi", "aur", "bhi", "hi", "hum",
    "tum", "main", "aap", "mera", "tera", "apna", "ek", "koi", "sab", "bas", "ab", "tha", "thi",
}


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]{2,}", (text or "").lower())


def _content_tokens(text: str) -> set[str]:
    return {t for t in _tokenize(text) if t not in _STOPWORDS}


def _ngrams(tokens: List[str], n: int = 4) -> set[tuple]:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


class MemeEngine:
    """
    Manages curated + community-learned memes, rotates reply archetypes,
    tracks recent phrasing persistently, detects repetition, and learns from reactions.
    """

    def __init__(self, state_path: Optional[str] = None, repo: Optional[str] = None, token: Optional[str] = None):
        base_dir = os.path.dirname(__file__)
        self.state_path = state_path or os.path.join(base_dir, "data", "learned_comedy.json")
        self.repo = repo or os.environ.get("GITHUB_REPO", "avinash893/aalu-server-bot")
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        self.lock = threading.Lock()

        self.memes: List[Dict[str, Any]] = list(MEME_CATALOG)
        self.recent_meme_ids: deque = deque(maxlen=50)
        self.recent_openers: deque = deque(maxlen=20)
        self.recent_replies: deque = deque(maxlen=35)
        self.recent_archetypes: deque = deque(maxlen=12)
        self.recent_phrases: deque = deque(maxlen=25)
        self.disliked_phrases: deque = deque(maxlen=40)
        self.learned_jokes: List[Dict[str, Any]] = []
        self.archetype_scores: Dict[str, float] = {k: 1.0 for k in COMEDY_ARCHETYPES}
        self.message_metadata: Dict[str, Dict[str, Any]] = {}  # discord_msg_id -> {archetype, reply, meme_ids, rated}
        self.repeats_blocked_count: int = 0

        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        self.load_state()

    def load_state(self):
        with self.lock:
            if not os.path.exists(self.state_path):
                return
            try:
                with open(self.state_path, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                self.recent_meme_ids = deque(data.get("recent_meme_ids", []), maxlen=50)
                self.recent_openers = deque(data.get("recent_openers", []), maxlen=20)
                self.recent_replies = deque(data.get("recent_replies", []), maxlen=35)
                self.recent_archetypes = deque(data.get("recent_archetypes", []), maxlen=12)
                self.recent_phrases = deque(data.get("recent_phrases", []), maxlen=25)
                self.disliked_phrases = deque(data.get("disliked_phrases", []), maxlen=40)
                self.learned_jokes = data.get("learned_jokes", [])
                saved_scores = data.get("archetype_scores", {})
                for k in COMEDY_ARCHETYPES:
                    if k in saved_scores:
                        self.archetype_scores[k] = max(0.25, min(3.5, float(saved_scores[k])))
                self.repeats_blocked_count = int(data.get("repeats_blocked_count", 0))
            except Exception as e:
                logger.warning(f"Failed loading learned comedy state: {e}")

    def save_state(self, sync_github: bool = False):
        with self.lock:
            data = {
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "recent_meme_ids": list(self.recent_meme_ids),
                "recent_openers": list(self.recent_openers),
                "recent_replies": list(self.recent_replies),
                "recent_archetypes": list(self.recent_archetypes),
                "recent_phrases": list(self.recent_phrases),
                "disliked_phrases": list(self.disliked_phrases),
                "learned_jokes": self.learned_jokes[-120:],
                "archetype_scores": self.archetype_scores,
                "repeats_blocked_count": self.repeats_blocked_count,
            }
            tmp = self.state_path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                os.replace(tmp, self.state_path)
            except Exception as e:
                logger.warning(f"Failed saving learned comedy state: {e}")
        if sync_github and self.repo and self.token:
            self._push_github(data)

    def _push_github(self, data: Dict[str, Any]):
        def _task():
            url = f"https://api.github.com/repos/{self.repo}/contents/data/learned_comedy.json"
            headers = {"Accept": "application/vnd.github.v3+json", "Authorization": f"token {self.token}"}
            sha = None
            try:
                r = requests.get(url, headers=headers, timeout=8)
                if r.status_code == 200:
                    sha = r.json().get("sha")
            except Exception:
                pass
            payload = {
                "message": "chore: update Tillu learned comedy state",
                "content": base64.b64encode(json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")).decode("utf-8"),
            }
            if sha:
                payload["sha"] = sha
            try:
                requests.put(url, headers=headers, json=payload, timeout=12)
            except Exception:
                pass

        threading.Thread(target=_task, daemon=True).start()

    def get_total_count(self) -> int:
        return len(self.memes) + len(self.learned_jokes)

    def get_category_counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for m in self.memes:
            c = m["category"]
            counts[c] = counts.get(c, 0) + 1
        if self.learned_jokes:
            counts["learned"] = len(self.learned_jokes)
        return counts

    def get_fresh_opener(self) -> str:
        """Picks a conversational opener that hasn't been used recently."""
        with self.lock:
            available = [op for op in DYNAMIC_OPENERS if op not in self.recent_openers]
            if not available:
                available = DYNAMIC_OPENERS
            chosen = random.choice(available)
            self.recent_openers.append(chosen)
            return chosen

    def pick_fresh_memes(self, category: Optional[str] = None, count: int = 3) -> List[Dict[str, Any]]:
        """Picks memes + high-rated learned jokes avoiding recently used items."""
        with self.lock:
            pool = list(self.memes)
            for idx, lj in enumerate(self.learned_jokes):
                if float(lj.get("score", 1.0)) >= 0.4:
                    pool.append({
                        "id": lj.get("id", f"learned_{idx}"),
                        "category": lj.get("style", "learned"),
                        "text": lj.get("text", ""),
                        "origin": f"Learned from {lj.get('author', 'Community')}",
                    })

            if category:
                cat_pool = [m for m in pool if m["category"].lower() == category.lower()]
                if cat_pool:
                    pool = cat_pool

            fresh_pool = [m for m in pool if m["id"] not in self.recent_meme_ids]
            if len(fresh_pool) < count:
                fresh_pool = pool

            selected = random.sample(fresh_pool, min(count, len(fresh_pool)))
            for m in selected:
                self.recent_meme_ids.append(m["id"])
            return selected

    def pick_comedy_archetype(self, user_query: str = "", exclude: Optional[List[str]] = None) -> Tuple[str, Dict[str, str]]:
        """Rotates across distinct reply archetypes weighted by community reaction scores."""
        excluded = set(exclude or [])
        with self.lock:
            # Never repeat the last 3 used archetypes if alternatives exist
            recent_block = set(list(self.recent_archetypes)[-3:]) | excluded
            candidates = [k for k in COMEDY_ARCHETYPES if k not in recent_block]
            if not candidates:
                candidates = [k for k in COMEDY_ARCHETYPES if k not in excluded] or list(COMEDY_ARCHETYPES.keys())

            q_low = (user_query or "").lower()
            weights = []
            for k in candidates:
                w = self.archetype_scores.get(k, 1.0)
                if k == "community_lore_callback" and not self.learned_jokes:
                    w *= 0.45
                if k == "pop_culture_remix" and len(self.recent_replies) >= 3:
                    # Keep movie-quote style at reasonable cap so it doesn't dominate every reply
                    w *= 0.75
                if any(word in q_low for word in ["why", "kaise", "kya", "how", "?"]) and k == "question_flip":
                    w *= 1.3
                weights.append(max(0.1, w))

            chosen_key = random.choices(candidates, weights=weights, k=1)[0]
            self.recent_archetypes.append(chosen_key)
            return chosen_key, COMEDY_ARCHETYPES[chosen_key]

    def get_prompt_injection(self, mood_name: str, user_query: str, archetype_key: Optional[str] = None) -> str:
        """
        Generates strict anti-repetition rules, archetype framing, learned community jokes,
        and recently used phrases to AVOID so Tillu gives genuinely varied replies.
        """
        category_map = {
            "sarcastic": "sarcastic",
            "funny": "funny",
            "sad_sarcastic": "sad_sarcastic",
            "savage": "savage",
            "wholesome": "wholesome",
        }
        target_cat = category_map.get((mood_name or "").lower(), "funny")

        q_low = (user_query or "").lower()
        if any(w in q_low for w in ["game", "play", "valorant", "bgmi", "stream", "live", "noob", "pro", "clutch", "headshot", "cs2"]):
            target_cat = "gaming"

        if archetype_key and archetype_key in COMEDY_ARCHETYPES:
            arch_key = archetype_key
            arch_info = COMEDY_ARCHETYPES[arch_key]
        else:
            arch_key, arch_info = self.pick_comedy_archetype(user_query)

        memes = self.pick_fresh_memes(target_cat, count=2)
        with self.lock:
            learned_top = sorted(self.learned_jokes, key=lambda x: float(x.get("score", 1.0)), reverse=True)[:4]
            recent_lines = [r[:90] for r in list(self.recent_replies)[-6:]]
            banned_phrases = list(BANNED_REPETITIVE_STARTERS) + list(OVERUSED_MEME_VERSES) + list(self.recent_phrases)[-8:]

        suggested_opener = self.get_fresh_opener()
        inspiration_lines = [f"- Vibe concept ({m['origin']}): don't copy verbatim, twist fresh if used: \"{m['text']}\"" for m in memes]
        for lj in learned_top:
            inspiration_lines.append(f"- Community inside-joke/learned line: \"{lj.get('text')}\"")

        lines = [
            "[ADAPTIVE COMEDY & ANTI-REPETITION ENGINE]:",
            f"- REQUIRED REPLY STYLE FOR THIS TURN: **{arch_info['label']}** (`{arch_key}`)",
            f"  Style Rule: {arch_info['guidance']}",
            f"- FORBIDDEN OVERUSED PHRASES (NEVER say or repeat): {', '.join(repr(p) for p in banned_phrases[:14])}.",
            f"- OPENER VARIETY: Vary your sentence start (jump straight into the point or try vibe \"{suggested_opener}\"). Never repeat your last reply's opener.",
        ]
        if recent_lines:
            lines.append("- DO NOT ECHO YOUR RECENT REPLIES (use a completely different structure and punchline):")
            for rl in recent_lines[-4:]:
                lines.append(f"  * Already said recently: \"{rl}\"")

        lines.append("- DYNAMIC MEME INSPIRATION (remix/twist fresh only when fitting, never copy-paste stock catchphrases):")
        lines.extend(inspiration_lines[:3])
        if arch_key not in ("pop_culture_remix", "community_lore_callback"):
            lines.append("- ORIGINAL HUMOR PRIORITY: Invent an original line tailored to this exact message rather than dropping a canned movie meme.")

        lines.append("- Length: 1 to 3 crisp, natural Hinglish sentences.")
        return "\n".join(lines)

    def is_repetitive_reply(self, candidate: str) -> Tuple[bool, str]:
        """Checks if a candidate reply repeats recent Tillu replies, banned openers, or overused meme verses."""
        if not candidate or len(candidate.strip()) < 4:
            return False, ""

        low = candidate.lower().strip()
        for banned in BANNED_REPETITIVE_STARTERS:
            if low.startswith(banned):
                return True, f"banned starter '{banned}'"

        for verse in OVERUSED_MEME_VERSES:
            if verse in low:
                return True, f"overused meme verse '{verse}'"

        cand_tokens = _tokenize(low)
        cand_content = _content_tokens(low)
        cand_4grams = _ngrams(cand_tokens, 4)

        with self.lock:
            recent_snap = list(self.recent_replies)[-15:]
            recent_ph = list(self.recent_phrases)[-15:] + list(self.disliked_phrases)

        for rp in recent_ph:
            if len(rp) >= 12 and rp in low:
                return True, f"recent phrase '{rp}'"

        cand_start = " ".join(cand_tokens[:3])
        for prev in recent_snap:
            prev_low = prev.lower().strip()
            if prev_low == low:
                return True, "exact duplicate of recent reply"
            prev_tokens = _tokenize(prev_low)
            if cand_start and len(cand_tokens) >= 5 and cand_start == " ".join(prev_tokens[:3]):
                return True, f"repeated opening '{cand_start}'"
            if cand_4grams and (cand_4grams & _ngrams(prev_tokens, 4)):
                return True, "shared 4-word phrase with recent reply"
            prev_content = _content_tokens(prev_low)
            if len(cand_content) >= 5 and len(prev_content) >= 5:
                overlap = len(cand_content & prev_content) / max(1, len(cand_content | prev_content))
                if overlap >= 0.58:
                    return True, f"high content overlap ({overlap:.2f})"

        return False, ""

    def note_repeat_blocked(self):
        with self.lock:
            self.repeats_blocked_count += 1

    def record_reply(
        self,
        reply_text: str,
        archetype: Optional[str] = None,
        meme_ids: Optional[List[str]] = None,
        message_id: Optional[int] = None,
    ):
        """Records a sent reply persistently so future turns never repeat its phrasing or hook."""
        clean = (reply_text or "").strip()
        if not clean:
            return
        with self.lock:
            self.recent_replies.append(clean[:320])
            # Extract opening/clause fingerprint (first 4-6 words) to block exact hook reuse
            words = _tokenize(clean)
            if len(words) >= 4:
                self.recent_phrases.append(" ".join(words[:4]))
            if archetype and archetype in COMEDY_ARCHETYPES:
                if not self.recent_archetypes or self.recent_archetypes[-1] != archetype:
                    self.recent_archetypes.append(archetype)
            for mid in (meme_ids or []):
                self.recent_meme_ids.append(mid)
            if message_id:
                if len(self.message_metadata) > 200:
                    oldest_key = next(iter(self.message_metadata))
                    self.message_metadata.pop(oldest_key, None)
                self.message_metadata[str(message_id)] = {
                    "archetype": archetype or (self.recent_archetypes[-1] if self.recent_archetypes else "observational_roast"),
                    "reply": clean[:320],
                    "meme_ids": meme_ids or [],
                    "score_delta": 0,
                }
        self.save_state()

    def attach_message_id(self, message_id: int, reply_text: str):
        """Links a sent Discord message ID to its reply metadata for emoji-reaction learning."""
        if not message_id:
            return
        with self.lock:
            arch = self.recent_archetypes[-1] if self.recent_archetypes else "observational_roast"
            if len(self.message_metadata) > 200:
                oldest_key = next(iter(self.message_metadata))
                self.message_metadata.pop(oldest_key, None)
            self.message_metadata[str(message_id)] = {
                "archetype": arch,
                "reply": (reply_text or "")[:320],
                "score_delta": 0,
            }

    def learn_meme(
        self,
        text: str,
        author: str = "Community",
        style: str = "learned",
        tags: Optional[List[str]] = None,
    ) -> Tuple[bool, str]:
        """Saves a new community joke, slang, or meme line into Tillu's adaptive vault."""
        clean = (text or "").strip().strip('"').strip("'")
        if len(clean) < 4:
            return False, "Joke/meme text too short!"
        low = clean.lower()
        with self.lock:
            if any(j.get("text", "").lower() == low for j in self.learned_jokes):
                return False, "Yeh meme/line pehle se hi Tillu ke learned vault me hai!"
            entry = {
                "id": f"learned_{int(time.time())}_{len(self.learned_jokes)}",
                "text": clean[:240],
                "author": author,
                "style": style,
                "tags": tags or [],
                "score": 1.2,
                "positive_reactions": 0,
                "negative_reactions": 0,
                "learned_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            }
            self.learned_jokes.append(entry)
        self.save_state(sync_github=True)
        return True, f"Learned new {style} line from {author}!"

    def record_text_critique(
        self,
        critique_text: str,
        message_id: Optional[int] = None,
        disliked_reply: str = "",
    ) -> Dict[str, Any]:
        """
        Learns from a user's written negative review / critique in chat:
        - Cools down the comedy archetype used on that message (or latest reply)
        - Blocks key phrasing from the disliked reply permanently in disliked_phrases
        - Shifts weight away from canned pop-culture memes when complaints mention repetition
        """
        low_crit = (critique_text or "").lower()
        target_reply = (disliked_reply or "").strip()
        target_arch = None

        with self.lock:
            meta = self.message_metadata.get(str(message_id)) if message_id else None
            if meta:
                target_arch = meta.get("archetype")
                if not target_reply:
                    target_reply = meta.get("reply", "")
            if not target_arch:
                target_arch = self.recent_archetypes[-1] if self.recent_archetypes else "pop_culture_remix"
            if not target_reply and self.recent_replies:
                target_reply = self.recent_replies[-1]

            if target_arch in self.archetype_scores:
                self.archetype_scores[target_arch] = round(max(0.25, self.archetype_scores[target_arch] - 0.25), 3)

            if any(w in low_crit for w in ["repeat", "same", "ek hi", "bar bar", "baar baar", "purana", "boring", "cringe"]):
                if "pop_culture_remix" in self.archetype_scores:
                    self.archetype_scores["pop_culture_remix"] = round(max(0.25, self.archetype_scores["pop_culture_remix"] - 0.30), 3)
                for fresh_arch in ("observational_roast", "deadpan_one_liner", "desi_metaphor"):
                    if fresh_arch in self.archetype_scores:
                        self.archetype_scores[fresh_arch] = round(min(3.5, self.archetype_scores[fresh_arch] + 0.15), 3)

            if target_reply:
                tokens = _tokenize(target_reply)
                if len(tokens) >= 4:
                    self.disliked_phrases.append(" ".join(tokens[:5]))
                if len(tokens) >= 8:
                    self.disliked_phrases.append(" ".join(tokens[-5:]))

        self.save_state()
        return {"cooled_archetype": target_arch, "blocked_reply": target_reply[:120]}

    def record_reaction_feedback(self, message_id: int, is_positive: bool = True) -> Optional[str]:
        """Learns from emoji reactions on Tillu replies: boosts winning styles, cools repetitive ones."""
        with self.lock:
            meta = self.message_metadata.get(str(message_id))
            if not meta:
                return None
            arch = meta.get("archetype", "observational_roast")
            curr = self.archetype_scores.get(arch, 1.0)
            delta = 0.15 if is_positive else -0.20
            self.archetype_scores[arch] = round(max(0.25, min(3.5, curr + delta)), 3)
            meta["score_delta"] = meta.get("score_delta", 0) + (1 if is_positive else -1)

            reply_text = meta.get("reply", "")
            # Update matching learned joke or auto-promote standout funny original reply on >=2 net positive reactions
            if reply_text:
                low_rep = reply_text.lower()
                matched_learned = False
                for lj in self.learned_jokes:
                    if lj.get("text", "").lower() in low_rep:
                        matched_learned = True
                        if is_positive:
                            lj["positive_reactions"] = lj.get("positive_reactions", 0) + 1
                            lj["score"] = round(min(4.0, float(lj.get("score", 1.0)) + 0.2), 2)
                        else:
                            lj["negative_reactions"] = lj.get("negative_reactions", 0) + 1
                            lj["score"] = round(max(0.1, float(lj.get("score", 1.0)) - 0.25), 2)
                if (
                    is_positive
                    and not matched_learned
                    and meta["score_delta"] >= 2
                    and 15 <= len(reply_text) <= 180
                    and not any(v in low_rep for v in OVERUSED_MEME_VERSES)
                    and not any(j.get("text", "").lower() == low_rep for j in self.learned_jokes)
                ):
                    self.learned_jokes.append({
                        "id": f"auto_{int(time.time())}",
                        "text": reply_text,
                        "author": "Community Top-Rated",
                        "style": arch,
                        "tags": ["auto_promoted"],
                        "score": 1.5,
                        "positive_reactions": meta["score_delta"],
                        "negative_reactions": 0,
                        "learned_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                    })
        self.save_state()
        return arch

    def get_comedy_stats(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "catalog_count": len(self.memes),
                "learned_count": len(self.learned_jokes),
                "recent_replies_tracked": len(self.recent_replies),
                "repeats_blocked": self.repeats_blocked_count,
                "archetype_scores": dict(self.archetype_scores),
                "top_learned": sorted(self.learned_jokes, key=lambda x: float(x.get("score", 1.0)), reverse=True)[:5],
            }

    def get_fallback_meme_response(self, context_type: str = "general") -> str:
        """
        Returns a completely fresh meme-infused string for offline/fallback scenarios,
        avoiding recent fallbacks.
        """
        opener = self.get_fresh_opener()
        if context_type == "minecraft_deleted":
            pool = [
                f"{opener} Minecraft server to kabka delete ho gaya re baba! Khatam, tata, bye-bye! Ab Aalu YouTube streams par live game khelta hai, wahan chalo: `/livetiming` 📺",
                f"{opener} Block todne wale din gaye bhai! Server permanently band ho chuka hai, YouTube live pe dhyan do: `/livetiming` 🚀",
                f"{opener} Server delete ho gaya fir bhi IP mang rahe ho! Aalu ke YouTube streams pe aao: https://youtube.com/@AALU_CHIPAS 🎮",
                f"{opener} Minecraft server ko to kabka mukti mil gayi! Ab YouTube gaming ka zamana hai: `/livetiming` 📺",
            ]
            chosen = random.choice(pool)
            self.record_reply(chosen, archetype="deadpan_one_liner")
            return chosen

        if context_type == "busy":
            meme = random.choice(self.pick_fresh_memes(category="sad_sarcastic", count=2))
            chosen = f"⚠️ {opener} Thoda server pe traffic aa gaya ({meme['text']}). 10 second me dubara pucho!"
            self.record_reply(chosen, archetype="self_aware_ai_drama")
            return chosen

        meme = random.choice(self.pick_fresh_memes(category="funny", count=2))
        chosen = f"{opener} {meme['text']} Bolo kya baat karni hai, Tillu sun raha hai! 🚀"
        self.record_reply(chosen, archetype="observational_roast")
        return chosen


# Global singleton instance
meme_engine = MemeEngine()
