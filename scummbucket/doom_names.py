"""Plain names and types for Doom's entries, in our own words.

A WAD holds eight-letter codes only. What each code shows is common knowledge about the game, checked by eye against the decoded pictures,
so every name here is a *suggestion*: the import marks it "suggested", and the code stays visible. An unknown code keeps its code and
stays unclassified.
"""

from collections import namedtuple
import re

from .doom_fonts import SETS

Label = namedtuple("Label", "name classification group")

MONSTERS, PLAYER, HAND, PICKUPS, AMMO = "Monsters", "Player", "Weapons in the hand", "Weapons to pick up", "Ammunition"
HEALTH, POWERS, KEYS, SHOTS, EFFECTS = "Health and armour", "Power-ups", "Keys", "Projectiles", "Effects"
LIGHTS, DECOR, GORE = "Lamps and torches", "Decorations", "Corpses and gore"


def _table(group, classification, text):
    return {code: Label(name, classification, group) for code, _, name in (row.strip().partition(" ") for row in text.split(";"))}


SPRITES = {
    **_table(PLAYER, "character", "PLAY Marine (player)"),
    **_table(MONSTERS, "creature", """POSS Zombieman; SPOS Shotgun guy; CPOS Chaingunner; SSWV Wolfenstein soldier; TROO Imp;
        SARG Demon (and Spectre); SKUL Lost Soul; HEAD Cacodemon; PAIN Pain Elemental; BOS2 Hell Knight; BOSS Baron of Hell; SKEL Revenant;
        FATT Mancubus; BSPI Arachnotron; VILE Arch-vile; SPID Spider Mastermind; CYBR Cyberdemon; BBRN Final boss brain;
        KEEN Commander Keen, hanging"""),
    **_table(HAND, "special_purpose_sprite", """PUNG Fist; SAWG Chainsaw; PISG Pistol; SHTG Shotgun; SHT2 Super shotgun; CHGG Chaingun;
        MISG Rocket launcher; PLSG Plasma rifle; BFGG BFG 9000; PISF Pistol, muzzle flash; SHTF Shotgun, muzzle flash;
        CHGF Chaingun, muzzle flash; MISF Rocket launcher, muzzle flash; PLSF Plasma rifle, muzzle flash; BFGF BFG 9000, muzzle flash"""),
    **_table(PICKUPS, "prop", """CSAW Chainsaw (pickup); SHOT Shotgun (pickup); SGN2 Super shotgun (pickup); MGUN Chaingun (pickup);
        LAUN Rocket launcher (pickup); PLAS Plasma rifle (pickup); BFUG BFG 9000 (pickup)"""),
    **_table(AMMO, "prop", """CLIP Bullet clip; AMMO Box of bullets; SHEL Shotgun shells; SBOX Box of shells; ROCK Rocket; BROK Box of rockets;
        CELL Energy cell; CELP Energy cell pack; BPAK Backpack"""),
    **_table(HEALTH, "prop", "STIM Stimpack; MEDI Medikit"),
    **_table(HEALTH, "animated_prop", "BON1 Health bonus; BON2 Armour bonus; ARM1 Green armour; ARM2 Blue armour"),
    **_table(POWERS, "animated_prop", """SOUL Soulsphere; MEGA Megasphere; PINV Invulnerability sphere; PINS Partial invisibility sphere;
        PMAP Computer map; PVIS Light goggles"""),
    **_table(POWERS, "prop", "SUIT Radiation suit; PSTR Berserk pack"),
    **_table(KEYS, "animated_prop", """BKEY Blue keycard; YKEY Yellow keycard; RKEY Red keycard; BSKU Blue skull key; YSKU Yellow skull key;
        RSKU Red skull key"""),
    **_table(SHOTS, "environmental_effect", """BAL1 Imp fireball; BAL2 Cacodemon fireball; BAL7 Baron and Hell Knight fireball;
        MISL Rocket and explosion; PLSS Plasma shot; PLSE Plasma shot, impact; BFS1 BFG shot; BFE1 BFG shot, impact; BFE2 BFG hit on a monster;
        MANF Mancubus fireball; FATB Revenant missile; FBXP Revenant missile, explosion; APLS Arachnotron plasma;
        APBX Arachnotron plasma, impact; BOSF Flying spawn cube"""),
    **_table(EFFECTS, "environmental_effect", """PUFF Bullet puff; BLUD Blood splash; TFOG Teleport flash; IFOG Item return flash;
        FIRE Arch-vile fire; BEXP Barrel explosion"""),
    **_table(DECOR, "animated_prop", "BAR1 Exploding barrel; CEYE Evil eye; COL5 Green column with beating heart"),
    **_table(LIGHTS, "animated_prop", """FCAN Burning barrel; TBLU Tall blue torch; TGRN Tall green torch; TRED Tall red torch;
        SMBT Short blue torch; SMGT Short green torch; SMRT Short red torch; TLMP Tall tech lamp; TLP2 Short tech lamp; FSKU Floating skull rock"""),
    **_table(LIGHTS, "prop", "COLU Floor lamp; CAND Candle; CBRA Candelabra"),
    **_table(DECOR, "prop", """ELEC Tall tech column; COL1 Tall green column; COL2 Short green column; COL3 Tall red column;
        COL4 Short red column; COL6 Red column with skull; TRE1 Burnt tree; TRE2 Large brown tree; SMIT Stalagmite;
        SMT2 Small stalagmite"""),
    **_table(GORE, "animated_prop", "GOR1 Hanging victim, twitching; POL3 Pile of skulls and candles; POL6 Impaled human, twitching"),
    **_table(GORE, "prop", """POL1 Impaled human; POL2 Skulls on a pole; POL4 Skull on a pole; POL5 Pool of blood and flesh;
        GOR2 Hanging victim, arms out; GOR3 Hanging victim, one-legged; GOR4 Hanging pair of legs; GOR5 Hanging leg;
        HDB1 Hanging victim, guts removed; HDB2 Hanging victim, guts and brain removed; HDB3 Hanging torso, looking down;
        HDB4 Hanging torso, open skull; HDB5 Hanging torso, looking up; HDB6 Hanging torso, brain removed; POB1 Pool of blood 1;
        POB2 Pool of blood 2; BRS1 Pool of brains"""),
}

WHO = {"POS": "Zombie soldier", "PO": "Zombie soldier", "BG": "Imp", "SGT": "Demon", "CAC": "Cacodemon", "BRS": "Baron of Hell", "CYB": "Cyberdemon",
       "SPI": "Spider Mastermind", "SKL": "Lost Soul", "BSP": "Arachnotron", "KNT": "Hell Knight", "VIL": "Arch-vile", "VI": "Arch-vile",
       "MAN": "Mancubus", "MN": "Mancubus",
       "PE": "Pain Elemental", "SKE": "Revenant", "SS": "Wolfenstein soldier", "BOS": "Final boss", "KEEN": "Commander Keen",
       "DM": "Demon, Cacodemon and other beasts", "PL": "Marine"}
ACTIONS = {"SIT": "notices you", "ACT": "wandering", "DTH": "death", "ATK": "attack", "PAIN": "pain", "PN": "pain", "DT": "death"}
SPOKEN = re.compile("(" + "|".join(sorted(WHO, key=len, reverse=True)) + ")(SIT|ACT|DTH|ATK|PAIN|PN|DT)(\\d?)")
SOUND_WORDS = """PISTOL Pistol shot; SHOTGN Shotgun shot; SGCOCK Shotgun pump; DSHTGN Super shotgun shot; DBOPN Super shotgun opens;
    DBLOAD Super shotgun loads; DBCLS Super shotgun closes; SAWUP Chainsaw starts; SAWIDL Chainsaw idling; SAWFUL Chainsaw cutting air;
    SAWHIT Chainsaw cutting flesh; RLAUNC Rocket launched; RXPLOD Rocket explodes; FIRSHT Fireball thrown; FIRXPL Fireball explodes;
    PLASMA Plasma shot; BFG BFG 9000 shot; PUNCH Punch hits; PSTART Lift starts; PSTOP Lift stops; DOROPN Door opens; DORCLS Door closes;
    BDOPN Fast door opens; BDCLS Fast door closes; STNMOV Floor or ceiling moves; SWTCHN Switch pressed; SWTCHX Exit switch pressed;
    ITEMUP Item picked up; WPNUP Weapon picked up; GETPOW Power-up picked up; ITMBK Item returns; OOF Marine grunts at a wall or landing;
    NOWAY Marine cannot use this; SLOP Body bursts; PDIEHI Marine, death below -50 % health; TELEPT Teleport; BAREXP Barrel explodes;
    TINK Chat message; RADIO Chat message; PLDETH Marine, death; CLAW Imp claw hits; HOOF Cyberdemon step; METAL Spider Mastermind step;
    BSPWLK Arachnotron step; SKEPCH Revenant punch hits; SKESWG Revenant swings; FLAMST Arch-vile fire starts; FLAME Arch-vile fire burns;
    BOSPIT Final boss launches a cube; BOSCUB Spawn cube flies"""
SOUNDS = {code: name for code, _, name in (row.strip().partition(" ") for row in SOUND_WORDS.split(";"))}

SONGS = {
    "doom2": """RUNNIN MAP01 Entryway; STALKS MAP02 Underhalls; COUNTD MAP03 The Gantlet; BETWEE MAP04 The Focus; DOOM MAP05 The Waste Tunnels;
        THE_DA MAP06 The Crusher; SHAWN MAP07 Dead Simple; DDTBLU MAP08 Tricks and Traps; IN_CIT MAP09 The Pit; DEAD MAP10 Refueling Base;
        STLKS2 MAP11 Circle of Death; THEDA2 MAP12 The Factory; DOOM2 MAP13 Downtown; DDTBL2 MAP14 The Inmost Dens;
        RUNNI2 MAP15 Industrial Zone; DEAD2 MAP16 Suburbs; STLKS3 MAP17 Tenements; ROMERO MAP18 The Courtyard; SHAWN2 MAP19 The Citadel;
        MESSAG MAP20 Gotcha!; COUNT2 MAP21 Nirvana; DDTBL3 MAP22 The Catacombs; AMPIE MAP23 Barrels o' Fun; THEDA3 MAP24 The Chasm;
        ADRIAN MAP25 Bloodfalls; MESSG2 MAP26 The Abandoned Mines; ROMER2 MAP27 Monster Condo; TENSE MAP28 The Spirit World;
        SHAWN3 MAP29 The Living End; OPENIN MAP30 Icon of Sin; EVIL MAP31 Wolfenstein; ULTIMA MAP32 Grosse; READ_M Story screens;
        DM2TTL Title screen; DM2INT Between levels""",
    "doom": """E1M1 E1M1 Hangar; E1M2 E1M2 Nuclear Plant; E1M3 E1M3 Toxin Refinery; E1M4 E1M4 Command Control; E1M5 E1M5 Phobos Lab;
        E1M6 E1M6 Central Processing; E1M7 E1M7 Computer Station; E1M8 E1M8 Phobos Anomaly; E1M9 E1M9 Military Base;
        INTRO Title screen; INTROA Title screen (AdLib version); INTER Between levels; VICTOR Story screens; BUNNY Episode 3 ending""",
}

# Interface pictures: whole names first, then patterns; ``{}`` is the pattern's part in brackets.
SCREEN, STATUS, MENU, TALLY = "Full screens", "Status bar", "Menus", "Between levels"
FACES = {"ST": "looking {side}", "TL": "turning left", "TR": "turning right", "OUCH": "badly hurt", "EVL": "grinning", "KILL": "raging"}
HEALTH_LEFT = ("80 % health or more", "60 to 79 % health", "40 to 59 % health", "20 to 39 % health", "under 20 % health")
SCREENS = {"TITLEPIC": "Title screen", "CREDIT": "Credits", "HELP": "Help screen", "HELP1": "Help screen 1", "HELP2": "Help screen 2",
           "BOSSBACK": "Final boss wall", "INTERPIC": "Between levels, background", "WIMAP0": "Episode 1 map", "WIMAP1": "Episode 2 map",
           "WIMAP2": "Episode 3 map", "VICTORY2": "Episode 2 ending", "ENDPIC": "Episode 4 ending", "PFUB1": "Episode 3 ending, left part",
           "PFUB2": "Episode 3 ending, right part"}
INTERFACE = [(re.compile(pattern), group, name) for pattern, group, name in (
    ("STBAR", STATUS, "Status bar"), ("STARMS", STATUS, "Weapons panel"), ("STDISK", STATUS, "Disk access icon"),
    ("STCDROM", STATUS, "CD access icon"), ("STTPRCNT", STATUS, "Large red percent sign"), ("STTMINUS", STATUS, "Large red minus"),
    (r"STTNUM(\d)", STATUS, "Large red digit {}"), (r"STYSNUM(\d)", STATUS, "Small yellow digit {}"),
    (r"STGNUM(\d)", STATUS, "Small grey digit {}"), (r"AMMNUM(\d)", STATUS, "Map mark digit {}"),
    ("STKEYS0", STATUS, "Blue keycard icon"), ("STKEYS1", STATUS, "Yellow keycard icon"), ("STKEYS2", STATUS, "Red keycard icon"),
    ("STKEYS3", STATUS, "Blue skull key icon"), ("STKEYS4", STATUS, "Yellow skull key icon"), ("STKEYS5", STATUS, "Red skull key icon"),
    (r"STFB(\d)", STATUS, "Face background, player {+}"), (r"STPB(\d)", STATUS, "Player background {+}"),
    ("STFGOD0", STATUS, "Face, invulnerable"), ("STFDEAD0", STATUS, "Face, dead"),
    ("BRDR_.*", STATUS, "View border, {edge}"),
    ("M_DOOM", MENU, "Game logo"), ("M_NGAME", MENU, "Text: New Game"), ("M_OPTION", MENU, "Text: Options"), ("M_LOADG", MENU, "Text: Load Game"),
    ("M_SAVEG", MENU, "Text: Save Game"), ("M_RDTHIS", MENU, "Text: Read This!"), ("M_QUITG", MENU, "Text: Quit Game"),
    ("M_SKULL(1|2)", MENU, "Menu skull {}"), ("M_NEWG", MENU, "Text: New Game (heading)"), ("M_SKILL", MENU, "Text: Choose Skill Level"),
    ("M_JKILL", MENU, "Skill 1: I'm too young to die"), ("M_ROUGH", MENU, "Skill 2: Hey, not too rough"), ("M_HURT", MENU, "Skill 3: Hurt me plenty"),
    ("M_ULTRA", MENU, "Skill 4: Ultra-Violence"), ("M_NMARE", MENU, "Skill 5: Nightmare!"), ("M_EPISOD", MENU, "Text: Which Episode?"),
    (r"M_EPI(\d)", MENU, "Text: name of episode {}"), ("M_PAUSE", MENU, "Text: Pause"), ("M_ENDGAM", MENU, "Text: End Game"),
    ("M_MESSG", MENU, "Text: Messages"), ("M_MSGON", MENU, "Text: on"), ("M_MSGOFF", MENU, "Text: off"), ("M_OPTTTL", MENU, "Text: Options (heading)"),
    ("M_SVOL", MENU, "Text: Sound Volume"), ("M_SFXVOL", MENU, "Text: Sfx Volume"), ("M_MUSVOL", MENU, "Text: Music Volume"),
    ("M_MSENS", MENU, "Text: Mouse Sensitivity"), ("M_DETAIL", MENU, "Text: Graphic Detail"), ("M_GDHIGH", MENU, "Text: high"),
    ("M_GDLOW", MENU, "Text: low"), ("M_SCRNSZ", MENU, "Text: Screen Size"), ("M_DISP", MENU, "Text: Display"), ("M_DISOPT", MENU, "Text: Display Options"),
    ("M_SGTTL", MENU, "Text: Save Game (heading)"), ("M_LGTTL", MENU, "Text: Load Game (heading)"),
    ("M_THERM(.)", MENU, "Slider, {slider}"), ("M_LS(LEFT|CNTR|RGHT)", MENU, "Save slot frame, {slot}"),
    (r"WINUM(\d)", TALLY, "Large digit {}"), ("WIMINUS", TALLY, "Minus sign"), ("WIPCNT", TALLY, "Percent sign"), ("WICOLON", TALLY, "Colon"),
    ("WIOSTK", TALLY, "Text: Kills"), ("WIOSTI", TALLY, "Text: Items"), ("WIOSTS", TALLY, "Text: Scrt"), ("WISCRT2", TALLY, "Text: Secret"),
    ("WIOSTF", TALLY, "Text: F."), ("WIF", TALLY, "Text: Finished"), ("WIENTER", TALLY, "Text: Entering"), ("WITIME", TALLY, "Text: Time"),
    ("WIPAR", TALLY, "Text: Par"), ("WISUCKS", TALLY, "Text: Sucks"), ("WIFRGS", TALLY, "Text: Frgs"), ("WIKILRS", TALLY, "Text: Killers"),
    ("WIVCTMS", TALLY, "Text: Victims"), ("WIMSTT", TALLY, "Text: Total"), ("WIMSTAR", TALLY, "Text: You"),
    (r"WIP([1-4])", TALLY, "Player {} mark"), (r"WIBP([1-4])", TALLY, "Player {} mark, dead"),
    (r"CWILV(\d\d)", TALLY, "Level name, MAP{++}"), (r"WILV(\d\d)", TALLY, "Level name, E{level}"),
    ("WISPLAT", TALLY, "Finished level mark"), (r"WIURH(\d)", TALLY, "You are here arrow {+}"), (r"WIA(\d{5})", TALLY, "Map animation {}"),
    (r"END(\d)", SCREEN, "Text: The End, picture {+}"),
)]
FACE = re.compile(r"STF(ST|TL|TR|OUCH|EVL|KILL)(\d)(\d?)")
SMALL_LETTER = re.compile(r"STCFN(\d{3})")
EDGES = {"TL": "top left", "T": "top", "TR": "top right", "L": "left", "R": "right", "BL": "bottom left", "B": "bottom", "BR": "bottom right"}
SLIDER = {"L": "left end", "M": "middle", "R": "right end", "O": "knob", "T": "empty slot"}
SLOT = {"LEFT": "left end", "CNTR": "middle", "RGHT": "right end"}

# Letter and digit sets, by the start of their codes.
FONTS = {row.code: row.name for row in SETS}

# Families of floors, ceilings and walls by the first letters of the code.
FLOORS = [(re.compile(pattern), name, classification) for pattern, name, classification in (
    (r"NUKAGE\d", "Nukage (toxic liquid)", "environmental_effect"), (r"[FS]WATER\d", "Water", "environmental_effect"),
    (r"LAVA\d", "Lava", "environmental_effect"), (r"BLOOD\d", "Blood", "environmental_effect"),
    ("RROCK0[5-8]", "Glowing cracked rock", "environmental_effect"), (r"SLIME(0\d|1[0-2])", "Slime", "environmental_effect"),
    (r"F_SKY\d?", "Sky marker (never drawn)", "special_purpose_sprite"), (r"GATE\d", "Teleporter pad", None), (r"TLITE.*", "Ceiling light", None),
    (r"(CRATOP).*", "Crate top", None), (r"STEP\d", "Step", None), (r"CONS.*", "Console top", None), (r"COMP.*", "Computer floor", None),
    (r"GRASS\d", "Grass", None), (r"(RROCK|GRNROCK|MFLR8).*", "Rock or dirt", None), (r"SLIME1[3-6]", "Industrial floor", None),
    (r"DEM1.*", "Marble with demon marks", None), (r"GRNLITE\d", "Green light", None), (r"CEIL.*", "Ceiling", None),
    (r"(FLOOR|FLAT|SFLR).*", "Floor or ceiling", None))]
WALLS = [(re.compile(pattern), group, name, classification) for pattern, group, name, classification in (
    ("SW1.*", "Switches", "Switch, not pressed", "interactive_scenery"), ("SW2.*", "Switches", "Switch, pressed", "interactive_scenery"),
    (r"(BIGDOOR|DOOR\d|SPCDOOR|EXITDOOR|TEKBRON|WOLFDOOR|ZDOOR|ZELDOOR).*", "Doors", "Door", "interactive_scenery"),
    (r"DOOR(BLU|RED|YEL)2?", "Doors", "Door frame with key colour", None), ("DOOR(STOP|TRAK)", "Doors", "Door edge", None),
    *((pattern, "Moving walls", name, "environmental_effect") for pattern, name in (
        ("BFALL.", "Blood fall"), ("SFALL.", "Slime fall"), ("WFALL.", "Water fall"), ("(BLODRIP|BLODGR).", "Dripping blood"),
        ("SLADRIP.", "Dripping slime"), ("DBRAIN.", "Boiling lava"), ("(FIREBLU|FIRELAV|FIREMAG|FIREWAL).", "Fire wall"),
        ("GSTFONT.", "Blood fountain"), ("ROCKRED.", "Glowing red rock"))),
    ("AASHITTY", "Unused", "Filler texture (position 0 is never drawn)", None), (r"SKY\d", "Skies", "Sky", None), ("EXIT(SIGN|STON)", "Signs and lights", "Exit sign", None),
    ("(LITE|TEKLITE|BRICKLIT).*", "Signs and lights", "Light", None),
    ("(CRAT|CRATE).*", "Crates", "Crate", None), ("(COMP|SPACEW|PLANET).*", "Computers and tech walls", "Computer or tech wall", None),
    ("(TEK|STAR|SILVER|SHAWN|METAL|SUPPORT|PLAT|PIPE|SPCDOOR).*", "Computers and tech walls", "Metal or tech wall", None),
    ("(MID|BRNSMAL|BRNBIG).*", "Grilles and bars", "Grille or bars", None), ("(STEP|LADDER).*", "Steps", "Step", None),
    ("(BRICK|BIGBRIK|BSTONE|STONE|STUCCO|CEMENT|GSTONE|GRAY|BROWN|TANROCK|ROCK|ASHWALL|ZIMMER|SLOPPY|SP_ROCK|SP_HOT|CRACKLE|BRONZE|MODWALL|ICKWALL|BLAKWAL|REDWALL|NUKE|SLAD|BRNPOIS|BRWIND|BROVINE|SKIN|SK|MARB|SP_|WOOD|PAN|ZZWOLF|ZZZFACE|GST).*",
     "Stone, brick, wood and flesh walls", "Wall", None))]
WALL_WORDS = [(re.compile(pattern), word) for pattern, word in (
    ("(BIGBRIK|BRICK|REDWALL).*", "Brick wall"), ("(SKIN|SKSNAKE|SKSPINE|SK_|SLOPPY|SP_DUDE).*", "Flesh or bone wall"),
    ("(MARB|SP_FACE|SP_HOT).*", "Marble or hell wall"), ("GST.*", "Gothic stone wall"), ("(WOOD|PAN).*", "Wood panel"),
    ("ZZWOLF.*", "Wolfenstein wall"), ("ZZZFACE.*", "Final boss wall part"), ("(ROCK|TANROCK|ASHWALL|SP_ROCK|ZIMMER|CRACKLE).*", "Rock wall"),
    (".*", "Stone or metal wall"))]


def _sound(code):
    if code in SOUNDS:
        return SOUNDS[code]
    match = SPOKEN.fullmatch(code)
    if match is None:
        return None
    return f"{WHO[match[1]]}, {ACTIONS[match[2]]}" + (f" {match[3]}" if match[3] else "")


def _interface(code):
    if match := FACE.fullmatch(code):
        kind, level, side = match[1], int(match[2]), match[3]
        looks = FACES[kind].format(side={"0": "right", "1": "ahead", "2": "left"}.get(side, "ahead"))
        if level < len(HEALTH_LEFT):
            return STATUS, f"Face, {looks}, {HEALTH_LEFT[level]}"
    if match := SMALL_LETTER.fullmatch(code):
        return "Small red letters", f"Small red letter {chr(int(match[1]))}"
    for pattern, group, name in INTERFACE:
        if match := pattern.fullmatch(code):
            part = match[1] if pattern.groups else ""
            number = int(part) if part.isdigit() else 0
            return group, (name.replace("{++}", f"{number + 1:02}").replace("{+}", str(number + 1)).replace("{level}", f"{number // 10 + 1}M{number % 10 + 1}")
                           .replace("{edge}", EDGES.get(code[5:], code)).replace("{slider}", SLIDER.get(part, part))
                           .replace("{slot}", SLOT.get(part, part)).replace("{}", part))
    return None


def label(game, kind, code):
    """The ``Label`` for an entry of ``kind``, or None when nothing is known about its code."""
    if kind == "sprite":
        return SPRITES.get(code)
    if kind == "sound":
        name = _sound(code.removeprefix("DS"))
        return Label(name, "sound_effect", None) if name else None
    if kind == "music" and not game.startswith("freedoom"):
        rows = (row.strip().partition(" ") for row in SONGS.get(game, "").split(";"))
        name = next((name for song, _, name in rows if song == code.removeprefix("D_")), None)
        return Label(name, "music", None) if name else None
    if kind == "font":
        return Label(FONTS[code], None, None) if code in FONTS else None
    if kind == "room":
        return Label(SCREENS[code], None, SCREEN) if code in SCREENS else None
    if kind == "picture":
        if code in SCREENS:
            return Label(SCREENS[code], "interface_picture", SCREEN)
        found = _interface(code)
        return Label(found[1], "interface_picture", found[0]) if found else None
    if kind == "flat":
        for pattern, name, classification in FLOORS:
            if pattern.fullmatch(code):
                return Label(name, classification or "surface_texture", "Moving floors" if classification == "environmental_effect" else None)
    if kind == "texture":
        for pattern, group, name, classification in WALLS:
            if pattern.fullmatch(code):
                if name == "Wall":
                    name = next(word for pattern, word in WALL_WORDS if pattern.fullmatch(code))
                return Label(name, classification or "surface_texture", group)
    return None
