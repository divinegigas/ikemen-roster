"""Facts about characters that their download pages don't state, checked by a person.

Keys are file names without the extension. An empty {} means "looked at, left out on purpose".
`adult` marks adult content, which the app hides until it's switched on.
"""
SF, SNK, MARVEL, DC, DARK = "Street Fighter", "SNK / KOF", "Marvel", "DC", "Darkstalkers"
ANIME, TOON, NINTENDO, ORIGINAL, JOKE = "Anime", "Cartoons", "Nintendo / Sega", "Originals", "Joke characters"
MEGA, CAPCOM, OTHER, MK = "Mega Man", "Other Capcom", "Other games", "Mortal Kombat"

# Creators whose files couldn't all be fight-tested, but whose links are checked every time.
UNTESTED_OK = {"PotS"}

BONUS = {"Duck Hunt", "Strength Training", "Catwalk", "SS1 Bonus", "Sky Chase"}
POTS_ORIGIN = {
    "Pocket Fighter": SF, "Street Fighter Alpha": SF, "Darkstalkers": DARK, "Capcom vs SNK": SF, "Capcom vs SNK?": SF,
    "Art Of Fighting": SNK, "Samurai Shodown": SNK, "Super Mario Bros.": NINTENDO, "Duck Hunt": NINTENDO,
    "Sonic 2": NINTENDO, "Shining Force II": NINTENDO,
}
POTS_GAME = {"Yuri Sakazaki": SNK, "Nakoruru": SNK, "Geese Howard": SNK, "B.B. Hood": DARK, "Demitri": DARK}
HOSTED_GAME = {"Evil Ken": SF, "Evil Ryu": SF, "Bubblum": OTHER}

# Basara-kun's page names each character and its game; this only sorts them.
BASARA_SECTION = {"clasicos": OTHER, "experim1": SNK, "original1": ORIGINAL, "adapt1": OTHER, "clay1": OTHER,
                  "capcom1": SF, "bromas": JOKE}
BASARA = {
    "b-mario": {"game": NINTENDO}, "tmnt": {"game": TOON}, "ukyo": {"game": SNK}, "shura": {"game": SNK},
    "joe-aodk": {"game": SNK}, "lupin": {"game": ANIME}, "genma": {"game": ANIME}, "reimu": {"game": OTHER},
    "shelly": {"game": OTHER, "adult": True},  # has a nude palette
    "fyuka": {"game": OTHER}, "Rai-EX": {"game": OTHER}, "Ryu-EX": {"game": SF}, "taiga": {"game": ANIME},
    "martha": {"adult": True},  # the page and readme call it NSFW
    "peak": {"adult": True},  # the readme says its sounds come from adult films
    "sg": {"game": MARVEL}, "bishamon": {"game": DARK}, "gai": {"game": SNK}, "RJoe": {"game": SNK},
    "KFF-old": {"game": ORIGINAL}, "megaman": {"game": MEGA}, "madgrinder": {"game": MEGA}, "quint": {"game": MEGA},
    "sniperjoe": {"game": MEGA}, "voltman": {"game": MEGA}, "napalm": {"game": MEGA}, "dean": {"game": CAPCOM},
    "lucia": {"game": CAPCOM}, "roxy": {"game": CAPCOM}, "cody": {"game": CAPCOM}, "kfm63": {"game": ORIGINAL},
    "evil": {"game": OTHER}, "ninja": {"game": MK}, "angry": {"game": MK}, "GohanZ2": {"name": "Gohan Z2 (joke)"},
    "taiga-AF": {"name": "Taiga Aisaka (joke)"}, "akuma-shin": {"game": SF},
    # the same fighter made twice, from different games
    "frosty1": {"name": "Bad Mr. Frosty (ClayFighter 1)"}, "taffy1": {"name": "Taffy (ClayFighter 1)"},
    "tiny1": {"name": "Tiny (ClayFighter 1)"}, "cyborg-rotr": {"name": "Cyborg (Rise of the Robots)"},
    "hobocop": {"name": "HoboCop (magazine sprites)"}, "scott-pilgrim": {"name": "Scott Pilgrim (joke)"},
    "military": {"creator": "Cadavelico"},  # hosted by Basara-kun; the file names its author
}

KOOPAKOOT = {
    "K_King": {"name": "King", "game": SNK, "origin": "SNK"}, "K_Takuma": {"name": "Takuma", "game": SNK, "origin": "SNK"},
    "K_Athena98": {"name": "Athena 98", "game": SNK, "origin": "SNK"},
    "K_Athena2003": {"name": "Athena 2003", "game": SNK, "origin": "SNK"},
    "K_Ash": {"name": "Ash Crimson", "game": SNK, "origin": "SNK"},
    "K_Lucky": {"name": "Lucky Glauber", "game": SNK, "origin": "SNK"},
    "K_Malin": {"name": "Malin", "game": SNK, "origin": "SNK"},
    "K_Dan": {"name": "Dan Hibiki", "game": SF, "origin": "Capcom"}, "K_Hugo": {"name": "Hugo", "game": SF, "origin": "Capcom"},
    "K_Gai": {"name": "Gai Tendo", "game": SNK, "origin": "Buriki One"},
    "K_Andy": {"name": "Andy Bogard 98", "game": SNK, "origin": "SNK"},
}

_SHADES = {"game": ORIGINAL, "origin": "S.H.A.D.E.S. of Manhattan"}
SEANALTLY = {
    **{k: {"name": n, **_SHADES} for k, n in {
        "moses": "Moses Maddigan", "Sabotage": "Sabotage", "snow": "Snow", "EXSnow2": "EX Snow", "Fray2010": "Fray",
        "Adamas": "Adamas", "EXAdamas2": "EX Adamas", "bloodtide": "Bloodtide", "zen": "Zenith", "thirteen": "Thirteen",
        "Wyldestar": "Wyldestar", "ruckus": "Ruckus", "byrne": "Byrne", "Apollo": "Apollo", "ApolloEX": "EX Apollo",
        "Exile": "Exile", "Garret": "Det. Garret Laurel", "trist": "Tristan"}.items()},
    "SabotageFBPals": {},  # palettes, not a character
    "SnakeUD": {"name": "Solid Snake", "game": OTHER, "origin": "Metal Gear"},
    "Rorschach": {"name": "Rorschach", "game": DC, "origin": "Watchmen"},
    "CMPunk": {"name": "CM Punk", "game": OTHER, "origin": "Wrestling"},
    "CvTWJin": {"name": "Jin Kazama", "game": OTHER, "origin": "Tekken"},
    "Squall": {"name": "Squall Leonhart", "game": OTHER, "origin": "Final Fantasy"},
    "CvWSubZero": {"name": "Sub-Zero", "game": MK, "origin": "Mortal Kombat"},
    "CvWMrX": {"name": "Mr. X", "game": OTHER, "origin": "Resident Evil"},
    "CvWHaggar": {"name": "Haggar", "game": CAPCOM, "origin": "Final Fight"},
}

_NARUTO, _BLEACH = {"game": ANIME, "origin": "Naruto"}, {"game": ANIME, "origin": "Bleach"}
ANJEL = {
    "AShermie": {"name": "Shermie", "game": SNK, "origin": "SNK"}, "AIori": {"name": "Iori Yagami", "game": SNK, "origin": "SNK"},
    "AItachi": {"name": "Itachi 2.0", **_NARUTO}, "itachi": {"name": "Itachi", **_NARUTO}, "zabuza": {"name": "Zabuza", **_NARUTO},
    "aDeidara": {"name": "Deidara", **_NARUTO}, "agaara": {"name": "Gaara", **_NARUTO}, "Hinata": {"name": "Hinata", **_NARUTO},
    "Hnaruto": {"name": "Naruto", **_NARUTO}, "Aichigo": {"name": "Ichigo", **_BLEACH}, "Arenji": {"name": "Renji", **_BLEACH},
    "kurisakiichigo": {"name": "Ichigo (first version)", **_BLEACH},
    "ayoh": {"name": "Yoh Asakura", "game": ANIME, "origin": "Shaman King"},
    "ATashigi": {"name": "Tashigi", "game": ANIME, "origin": "One Piece"},
    "shadow": {"name": "Shadow", "game": NINTENDO, "origin": "Sonic the Hedgehog"},
}

NGEO = {
    "Nao": {"name": "Nao & Unknown", "game": SNK, "origin": "Original, KOF style"},
    "N_Hiryu": {"name": "Nekkyou no Hiryu", "creator": "NGeo", "game": CAPCOM, "origin": "Strider"},
    **{k: {} for k in ("DmC_Lb", "CSIII-Mugen", "Kof_Archives", "SSF2_HR_LifebarsBeta", "CSX_Training_Room",
                       "kof_arhives_template")},
}
_KOF = {"game": SNK, "origin": "The King of Fighters"}
NESTS = {
    "ak": {"name": "Another K'", **_KOF}, "hiel": {"name": "Hiel", **_KOF}, "nao": {"name": "Nao", **_KOF},
    "kula_akof": {"name": "Kula", **_KOF}, "shen_akof": {"name": "Shen Woo", **_KOF}, "leona_akof": {"name": "Leona", **_KOF},
    "sula": {"name": "Sula", "creator": "NAO & T-K", **_KOF},
    "maxima-typeb-_akof": {"name": "Maxima Type B", "creator": "CrossCat", **_KOF},
}

CYANIDE = {
    "gotenks_ssj3": {"name": "Gotenks SSJ3", "game": ANIME, "origin": "Dragon Ball Z"},
    "buu": {"name": "Kid Buu", "game": ANIME, "origin": "Dragon Ball Z"},
    "sasuke": {"name": "Sasuke", **_NARUTO}, "sakura_C": {"name": "Sakura", **_NARUTO},
    "simba": {"name": "Simba", "game": TOON, "origin": "The Lion King"},
    "Rayman": {"name": "Rayman", "game": OTHER, "origin": "Rayman"},
    "mukai": {"name": "Mukai", **_KOF}, "Vice_C": {"name": "Vice", **_KOF},
    "Oni_C": {"name": "Oni Inomura", "game": OTHER, "origin": "Rage of the Dragons"},
    "Sonic_Battle_ME": {"name": "Sonic Battle pack", "game": NINTENDO, "origin": "Sonic Battle"},
    "Black_heart": {"name": "Blackheart", "game": MARVEL, "origin": "Marvel"},
    "Omega_Red": {"name": "Omega Red", "game": MARVEL, "origin": "Marvel"},
    "Shuma_Gorath": {"name": "Shuma-Gorath", "game": MARVEL, "origin": "Marvel"},
    "kirby": {"name": "Kirby", "game": NINTENDO, "origin": "Kirby"},
    "Terry_C": {"name": "Pocket Terry", "game": SNK, "origin": "Fatal Fury"},
    "Rikuo_C": {"name": "Rikuo", "game": DARK, "origin": "Darkstalkers"},
    "Lee_Rekka": {"name": "Lee Rekka", "game": SF, "origin": "Street Fighter"},
    "gig": {"name": "Gig", "game": OTHER, "origin": "Guilty Gear Dust Strikers"},
    "talon": {"name": "Talon", "game": OTHER, "origin": "Primal Rage"},
    "rocknroll": {}, "plant": {}, "scops": {},  # stages and sound packs
}

_DBZ = {"game": ANIME, "origin": "Dragon Ball Z"}
CYBASTER = {
    "nxc_ryu": {"name": "NXC Ryu", "creator": "Cybaster", "game": SF, "origin": "Namco x Capcom"},
    "GokuZ2": {"name": "Goku Z2", **_DBZ}, "SatanZ2": {"name": "Mr. Satan Z2", **_DBZ}, "SSJ_GokuZ2": {"name": "SSJ Goku Z2", **_DBZ},
    "GohanZ2": {"name": "Gohan Z2", **_DBZ}, "FreezaZ2": {"name": "Freeza Z2 (beta)", **_DBZ},
    "VegetaZ2": {"name": "Vegeta Z2", "adult": True, **_DBZ},  # the readme mentions age-gated NSFW bonus material
}

_TMNT = {"game": TOON, "origin": "Teenage Mutant Ninja Turtles"}
DCAT = {
    "Dcat_Leo": {"name": "Leonardo", **_TMNT}, "Dcat_Raph": {"name": "Raphael", **_TMNT},
    "Dcat_Mike": {"name": "Michelangelo", **_TMNT}, "Dcat_Don": {"name": "Donatello", **_TMNT},
    "Dcat_Skate": {"name": "Skate Hunter", "game": NINTENDO, "origin": "Streets of Rage"},
}

LUVLY = {
    "alfred": {"name": "Alfred", "game": SNK, "origin": "Fatal Fury"}, "baiken": {"name": "Baiken", "game": OTHER, "origin": "Guilty Gear"},
    "cammy": {"name": "Cammy", "game": SF, "origin": "Street Fighter"}, "chipp": {"name": "Chipp Zanuff", "game": OTHER, "origin": "Guilty Gear"},
    "chunli": {"name": "Chun-Li", "game": SF, "origin": "Street Fighter"}, "demitri": {"name": "Demitri", "game": DARK, "origin": "Darkstalkers"},
    "gambit": {"name": "Gambit", "game": MARVEL, "origin": "Marvel"}, "gen": {"name": "Gen", "game": SF, "origin": "Street Fighter"},
    "hwan": {"name": "Kim Dong Hwan", "game": SNK, "origin": "Garou: Mark of the Wolves"},
    "jaehoon": {"name": "Kim Jae Hoon", "game": SNK, "origin": "Garou: Mark of the Wolves"},
    "yashiro": {"name": "Yashiro Nanakase", **_KOF}, "neoseph": {"name": "Neo-Sephiroth", "game": OTHER, "origin": "Final Fantasy"},
}

BALTHAZAR = {  # page char_<key>.html
    "quickman": {"Quickman": {"name": "Quick Man", "creator": "Balthazar & Infinite", "game": MEGA, "origin": "Mega Man"}},
    "firequacker": {"FireQuacker": {"name": "Fire Quacker", "creator": "Balthazar & KoopaKoot", "game": ORIGINAL, "origin": "Original"}},
    "gatoc2": {"GatoZ2": {"name": "Gato", "creator": "Balthazar & Jango", "game": OTHER, "origin": "Chrono Trigger"}},
    "dragontank": {"dragontank": {"name": "Dragon Tank", "creator": "The_None & Balthazar", "game": OTHER, "origin": "Chrono Trigger"}},
    "bluestreakds": {"SD_Bluestreak": {"name": "SD Bluestreak", "game": ORIGINAL, "origin": "Original"}},
    "davidbell": {"davidbell": {"name": "David Bell", "creator": "The_None & Balthazar", "game": JOKE, "origin": "Film"}},
    "sentro": {"sentro": {"name": "Sentro", "creator": "The_None & Balthazar", "game": ORIGINAL, "origin": "Not stated"}},
    "mekadragon": {"Meka_Dragon": {"name": "Meka Dragon", "creator": "O Ilusionista & Balthazar", "game": MEGA, "origin": "Mega Man"}},
    "bowser": {"bowser_smw": {"name": "Bowser", "creator": "Alexei Roschak", "game": NINTENDO, "origin": "Super Mario World"}},
}

# Infinity Mugen Team: section of the site -> "Game" filter; origins and names that belong elsewhere
IMT_SECTION = {"Anime": ANIME, "Cartoons": TOON, "CvS": SF, "Cyberbots": CAPCOM, "DC": DC, "KoF": SNK, "Marvel": MARVEL,
               "Megaman": MEGA, "MvC": MARVEL, "Nintendo": NINTENDO, "PocketFighter": SF, "RedEarth": CAPCOM, "SF3": SF,
               "SMvC": CAPCOM, "TMNT": TOON}
IMT_STYLE = {"CvS": "Capcom vs. SNK", "MvC": "Marvel vs. Capcom", "SMvC": "Marvel vs. Capcom", "DC": "Marvel vs. Capcom",
             "PocketFighter": "Pocket Fighter"}
IMT_ORIGIN = {"Street Fighter": SF, "Darkstalkers": DARK, "DarkStalkers": DARK, "MegaMan": MEGA, "Final Fantasy": OTHER,
              "Cooking Mama Cook Off": OTHER, "Megaman Legends": MEGA, "Marvel Super Heroes vs. Street Fighter": MARVEL}
IMT_GAME = {
    **{("CvS", n): SNK for n in ("Kim", "Terry", "Rock", "Rugal")},
    **{("MvC", n): SF for n in ("Cammy", "Charlie", "Ken", "M. Bison", "Ryu")},
    **{("MvC", n): DARK for n in ("Anakaris", "Lilith")}, **{("MvC", n): MEGA for n in ("Megaman", "Roll", "Servbot")},
    **{("MvC", n): CAPCOM for n in ("Amingo", "Abyss", "Jill Valentine", "SonSon", "Strider Hiryu")},
    **{("PocketFighter", "Pocket " + n): DARK for n in ("Delicia", "Lei-Lei", "Morrigan")},
    ("PocketFighter", "Pocket Tessa"): CAPCOM,
}
IMT = {  # id without "imt/" -> corrections; three of the site's own labels point at another character's file
    "laspacho-fireman": {"name": "Fireman"}, "redhot-guile-v3": {"name": "Guile", "creator": "RedHot", "game": SF},
    "formermembers-chansey": {"name": "Chansey"},
    "marancv-deadgodvega": {"name": "Dead God Vega", "creator": "MaranCV"},
    "marancv-mrsaikyov1": {"name": "Mr. Saikyo", "creator": "MaranCV"},
    "marancv-senseikenx": {"name": "Sensei Ken", "creator": "MaranCV"},
    "marancv-violentryu2-0": {"name": "Violent Ryu", "creator": "MaranCV"},
    "pocketfighter-pocfelicia-7z": {"name": "Pocket Felicia"}, "zvitor-mrfantastic": {"name": "Mr. Fantastic"},
    "zvitor-johnstewart": {"name": "Green Lantern (John Stewart)"}, "zvitor-isaiah": {"name": "Isaiah Bradley"},
    "downloads-primesentinelattack": {"name": "Prime Sentinels", "bonus": True},
    "formermembers-adrenaline": {"name": "Adrenaline"}, "formermembers-sonicv2": {"name": "Sonic"},
    "avx-deadpool": {"name": "Deadpool"}, "redearth-re-ravange-7z": {"name": "Ravange"},
    "trasgo7-lavia-4mar2008": {"name": "Lavia", "adult": True},  # bare-chested in her portrait
    "acey-snakeeyes": {"game": TOON}, "acey-haggar": {"game": CAPCOM}, "redhot-mvc2-norimaro": {"game": MARVEL},
    "vyn-xsf3evilryux": {"name": "Evil Ryu (Street Fighter 3)"},
    "vyn-xmvcevilryux": {"name": "Evil Ryu (Marvel vs. Capcom)"},
    # the page credits someone else, but the file, its folder and its name all agree
    "sludge-abyss": {"creator": "Sludge"}, "sludge-sabre": {"creator": "Sludge"},
    "darkcipherlucius-mvc-eoh-dan-dcl": {"creator": "DarkCipherLucius"},
}

# names come from inside each file, because the file names are ambiguous (which "Vega"?)
WARUSAKI = {
    **{"cvs" + n: {"game": SF, "origin": "Capcom", "style": "Capcom vs. SNK"} for n in
       "cammy chunli dan gouki guile guy ingrid juni karin ken mika rolento ryu sakura vega yun zangief".split()},
    **{"cvs" + n: {"game": SNK, "origin": "SNK", "style": "Capcom vs. SNK"} for n in
       "athena benimaru geese g_rugal haohmaru hibiki hotaru kim king kuroko kyo nakoruru rock rugal ryo terry todo vice "
       "yamazaki yuri".split()},
    **{"cvs" + n: {"game": CAPCOM, "origin": "Capcom", "style": "Capcom vs. SNK"} for n in
       "commando hayato jill sieger".split()},
    "cvslilith": {"game": DARK, "origin": "Capcom", "style": "Capcom vs. SNK"},
    **{n: {"game": ANIME, "origin": "JoJo's Bizarre Adventure"} for n in "dio fdio jotaro shadowdio vanillaice".split()},
}
LOGANIR = {  # page of his blog -> character
    "electro-recharged-by-loganir-and-verz36": {"name": "Electro Recharged", "creator": "Loganir & Verz36", "game": MARVEL},
    "bane": {"name": "Bane", "game": DC}, "loganir-mugen-projects-character_9": {"name": "Astonishing Cyclops", "game": MARVEL},
    "sandman": {"name": "Sandman", "game": MARVEL}, "thor_6270": {"name": "The Mighty Thor", "game": MARVEL},
    "wonder-woman": {"name": "Wonder Woman", "game": DC},
}
OMEGAPSYCHO = {"hxxdj3q0t6ygjvq": "Liu Kang", "ggb92dyhxa4788w": "Scorpion", "ouaobxuxi97ttc9": "Sub-Zero"}

BUNDLES = {
    "Street Fighter starter": ["pots/ryu", "jmorphman/ken", "jmorphman/chun-li", "jmorphman/guile", "pots/cammy",
                               "pots/vega-m-bison", "pots/sakura-kasugano", "pots/guy"],
    "SNK starter": ["jmorphman/kyo-kusanagi", "jmorphman/benimaru-nikaido", "pots/geese-howard", "jmorphman/ryo-sakazaki",
                    "pots/yuri-sakazaki", "jmorphman/king", "jmorphman/kim-kaphwan", "pots/nakoruru"],
    "Darkstalkers": ["jmorphman/demitri", "jmorphman/b-b-hood", "pots/morrigan-aensland", "pots/lei-lei-hsien-ko",
        "basara/bishamon", "imt/mvc2-mvc2-anakaris-7z", "imt/mvc2-mvc2-donovan-7z", "imt/mvc2-mvc2-jedah-7z"],
    "Marvel starter": ["imt/mvc2-mvc2-spiderman-7z", "imt/mvc2-mvc2-wolverine-7z", "imt/mvc2-mvc2-ironman-7z",
        "imt/mvc2-mvc2-hulk-7z", "imt/mvc2-mvc2-captainamerica-7z", "imt/mvc2-mvc2-storm-7z",
        "imt/mvc2-mvc2-venom-7z", "imt/mvc2-mvc2-magneto-7z"],
    "DC heroes": ["imt/uploads-infinitybatman", "imt/zvitor-aquaman", "imt/zvitor-greenarrow2",
        "imt/zvitor-johnstewart", "seanaltly/rorschach"],
    "Anime starter": ["cybaster/gokuz2", "cybaster/freezaz2", "anjel/hnaruto", "anjel/itachi", "anjel/aichigo",
        "anjel/arenji", "anjel/ayoh", "basara/taiga"],
    "Cartoon starter": ["imt/warner-homero", "imt/warner-peter", "imt/warner-bender", "imt/warner-leela",
        "imt/warner-pedro", "imt/warner-mr-increible", "dcat/dcat-leo", "dcat/dcat-raph"],
    "Nintendo and Sega": ["imt/formermembers-supermario", "imt/formermembers-superluigi", "balthazar/bowser-smw",
        "imt/formermembers-kirby", "imt/formermembers-fox0-7", "imt/formermembers-yoshi3rev",
        "imt/formermembers-sonicv2", "anjel/shadow"],
}
