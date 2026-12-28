extends RefCounted
## What things are, what they are worth, what chests hold, and the stash kept between
## expeditions. Pure data and rules, no nodes. The tables are read-only constants.
##
## Everything found is a stack: {item_id: String, qty: int}.
## Prices go through sell_price(), so the satchel, the stash and the merchant agree.

## `sell_mult` scales what a merchant pays for the whole tier. At 1.0 he pays the printed value.
const RARITIES := {
	"common": {"rank": 0, "label": "Common", "color": Color("a7a6ac"), "sell_mult": 1.0},
	"uncommon": {"rank": 1, "label": "Uncommon", "color": Color("52e088"), "sell_mult": 1.0},
	"rare": {"rank": 2, "label": "Rare", "color": Color("3a7bff"), "sell_mult": 1.0},
	"epic": {"rank": 3, "label": "Epic", "color": Color("e055ff"), "sell_mult": 1.0},
	"legendary": {"rank": 4, "label": "Legendary", "color": Color("ffd850"), "sell_mult": 1.0},
}

## Mana and gold pull apart on purpose: Miststone keeps you casting, Voidglass pays.
## `yield` is [fewest, most] fragments. It is a reserved word, so read it as crystal["yield"].
const CRYSTAL_TYPES := {
	"miststone": {
		"name": "Miststone", "rarity": "common", "color": Color("8cd8ff"), "glow": Color("24c8ff"),
		"mana_total": 45.0, "siphon_time": 1.8, "yield": [2, 3], "fragment_item": "frag_miststone",
		"unit_value": 12, "weight": 0.6, "role": "Reliable mana recovery & basic focusing powder",
	},
	"verdant_shard": {
		"name": "Verdant Shard", "rarity": "uncommon", "color": Color("52e088"), "glow": Color("26c468"),
		"mana_total": 32.0, "siphon_time": 2.5, "yield": [2, 3], "fragment_item": "frag_verdant_shard",
		"unit_value": 35, "weight": 0.8, "role": "Restorative vitality & stamina elixir reagent",
	},
	"aetherite": {
		"name": "Aetherite", "rarity": "rare", "color": Color("3a7bff"), "glow": Color("1e64ff"),
		"mana_total": 28.0, "siphon_time": 3.2, "yield": [1, 2], "fragment_item": "frag_aetherite",
		"unit_value": 85, "weight": 1.1, "role": "Arcane focus & spell upgrade crystal",
	},
	"voidglass": {
		"name": "Voidglass", "rarity": "epic", "color": Color("e055ff"), "glow": Color("c42bff"),
		"mana_total": 14.0, "siphon_time": 4.2, "yield": [1, 2], "fragment_item": "frag_voidglass",
		"unit_value": 190, "weight": 1.4, "role": "High-value contraband & void-ward crafting",
	},
	"astral_heart": {
		"name": "Astral Heart", "rarity": "legendary", "color": Color("ffd850"), "glow": Color("ffae24"),
		"mana_total": 22.0, "siphon_time": 5.2, "yield": [1, 1], "fragment_item": "frag_astral_heart",
		"unit_value": 480, "weight": 1.8, "role": "Master relic progression & ancient sanctuary core",
	},
}

const CATEGORIES: Array[String] = ["crystal", "relic", "scroll", "consumable", "artifact", "forage"]
## What nimble fingers can lift from a satchel. Bottles clink, so thieves leave them.
const STEALABLE: Array[String] = ["crystal", "relic", "scroll", "artifact", "forage"]

## The design names fragments the other way round. get_item(), sell_price() and the stash
## functions that take an id understand both. The stash itself only ever holds catalog ids.
const DESIGN_NAMES := {
	"miststone_fragment": "frag_miststone", "verdant_fragment": "frag_verdant_shard",
	"aetherite_fragment": "frag_aetherite", "voidglass_fragment": "frag_voidglass",
	"astral_heart_fragment": "frag_astral_heart",
}

## `effect` holds what using one does. mana, stamina, health and heal restore that much; health
## and heal are both hit points. stamina_buff_sec and aegis_sec last that many seconds.
## `scroll` names the spell a forbidden scroll casts.
const ITEMS := {
	# Crystal fragments. Value and weight match CRYSTAL_TYPES.
	"frag_miststone": {
		"id": "frag_miststone", "name": "Miststone Fragment", "rarity": "common", "category": "crystal",
		"value": 12, "weight": 0.6, "max_stack": 12, "icon_glyph": "◇",
		"description": "Cool and faintly damp. Mages grind it to powder to steady a wavering focus.",
		"uses": ["Merchant Sale", "Focusing Powder"] as Array[String], "usable": false, "effect": {},
	},
	"frag_verdant_shard": {
		"id": "frag_verdant_shard", "name": "Verdant Fragment", "rarity": "uncommon", "category": "crystal",
		"value": 35, "weight": 0.8, "max_stack": 10, "icon_glyph": "◈",
		"description": "Grown, not cut. Left on soil overnight, it is always found a little deeper.",
		"uses": ["Merchant Sale", "Tonic Reagent", "Stamina Elixir"] as Array[String], "usable": false, "effect": {},
	},
	"frag_aetherite": {
		"id": "frag_aetherite", "name": "Aetherite Fragment", "rarity": "rare", "category": "crystal",
		"value": 85, "weight": 1.1, "max_stack": 8, "icon_glyph": "◆",
		"description": "Every face meets at the same exact angle. No jeweller will admit to cutting it.",
		"uses": ["Merchant Sale", "Spell Upgrade", "Staff Focus"] as Array[String], "usable": false, "effect": {},
	},
	"frag_voidglass": {
		"id": "frag_voidglass", "name": "Voidglass Fragment", "rarity": "epic", "category": "crystal",
		"value": 190, "weight": 1.4, "max_stack": 6, "icon_glyph": "❖",
		"description": "Spells slide off it. The Academy forbids owning any, and pays well for it.",
		"uses": ["Merchant Sale", "Void Ward"] as Array[String], "usable": false, "effect": {},
	},
	"frag_astral_heart": {
		"id": "frag_astral_heart", "name": "Astral Heart", "rarity": "legendary", "category": "crystal",
		"value": 480, "weight": 1.8, "max_stack": 4, "icon_glyph": "✦",
		"description": "It ticks once a second and has never been wrong. Older than the sanctuary around it.",
		"uses": ["Merchant Sale", "Master Relic", "Sanctuary Core"] as Array[String], "usable": false, "effect": {},
	},
	# Common finds.
	"pilgrim_bell": {
		"id": "pilgrim_bell", "name": "Pilgrim Bell", "rarity": "common", "category": "relic",
		"value": 18, "weight": 1.2, "max_stack": 4, "icon_glyph": "▲",
		"description": "Pitted iron, no clapper. Pilgrims swear it still rings when a door opens far away.",
		"uses": ["Merchant Sale", "Charm Making"] as Array[String], "usable": false, "effect": {},
	},
	"ash_scroll": {
		"id": "ash_scroll", "name": "Ash Scroll", "rarity": "common", "category": "scroll",
		"value": 22, "weight": 0.4, "max_stack": 6, "icon_glyph": "▤",
		"description": "Singed paper tied with flax. The same line, copied out four hundred times.",
		"uses": ["Merchant Sale", "Spell Study"] as Array[String], "usable": false, "effect": {},
	},
	"moss_tonic": {
		"id": "moss_tonic", "name": "Moss Tonic", "rarity": "common", "category": "consumable",
		"value": 25, "weight": 0.7, "max_stack": 5, "icon_glyph": "●",
		"description": "Tastes of rain and old stone. Mends scrapes and puts the spring back in tired legs.",
		"uses": ["Drink: Stamina & Health", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"stamina": 50.0, "health": 25.0},
	},
	# Uncommon finds.
	"river_charm": {
		"id": "river_charm", "name": "River Charm", "rarity": "uncommon", "category": "relic",
		"value": 48, "weight": 0.5, "max_stack": 4, "icon_glyph": "○",
		"description": "A holed river stone in a copper frame. Hold it to your ear and it counts in twos.",
		"uses": ["Merchant Sale", "Charm Making"] as Array[String], "usable": false, "effect": {},
	},
	"wax_grimoire": {
		"id": "wax_grimoire", "name": "Wax-Bound Grimoire", "rarity": "uncommon", "category": "scroll",
		"value": 55, "weight": 1.5, "max_stack": 3, "icon_glyph": "▥",
		"description": "Waxed hide over a bare wooden spine. Half its spells begin with the word IF.",
		"uses": ["Merchant Sale", "Spell Study"] as Array[String], "usable": false, "effect": {},
	},
	"mana_phial": {
		"id": "mana_phial", "name": "Mana Phial", "rarity": "uncommon", "category": "consumable",
		"value": 45, "weight": 0.6, "max_stack": 5, "icon_glyph": "◉",
		"description": "Bottled ley light. The glass hums louder the nearer it comes to a staff.",
		"uses": ["Drink: Mana", "Merchant Sale"] as Array[String], "usable": true, "effect": {"mana": 35.0},
	},
	# Rare finds.
	"cobalt_mirror": {
		"id": "cobalt_mirror", "name": "Cobalt Mirror", "rarity": "rare", "category": "relic",
		"value": 110, "weight": 1.4, "max_stack": 2, "icon_glyph": "◎",
		"description": "A blue disk with three silver teeth. Your reflection arrives a moment late.",
		"uses": ["Merchant Sale", "Ward Crafting"] as Array[String], "usable": false, "effect": {},
	},
	"lapis_scroll": {
		"id": "lapis_scroll", "name": "Lapis Scroll", "rarity": "rare", "category": "scroll",
		"value": 125, "weight": 0.7, "max_stack": 3, "icon_glyph": "▦",
		"description": "An enamel tube, capped at both ends. The verse inside is only ones and noughts.",
		"uses": ["Merchant Sale", "Spell Upgrade"] as Array[String], "usable": false, "effect": {},
	},
	"aether_focus": {
		"id": "aether_focus", "name": "Aether Focus", "rarity": "rare", "category": "artifact",
		"value": 140, "weight": 1.3, "max_stack": 2, "icon_glyph": "✧",
		"description": "Cobalt prongs meant to grip a crystal. They fit every staff ever made, exactly.",
		"uses": ["Merchant Sale", "Staff Focus", "Spell Upgrade"] as Array[String], "usable": false, "effect": {},
	},
	# Epic finds.
	"moonbone_idol": {
		"id": "moonbone_idol", "name": "Moonbone Idol", "rarity": "epic", "category": "relic",
		"value": 240, "weight": 2.2, "max_stack": 1, "icon_glyph": "◐",
		"description": "A hollow figure in an amethyst cradle. Something small and patient blinks inside.",
		"uses": ["Merchant Sale", "Master Relic"] as Array[String], "usable": false, "effect": {},
	},
	"orchid_codex": {
		"id": "orchid_codex", "name": "Orchid Codex", "rarity": "epic", "category": "scroll",
		"value": 265, "weight": 2.0, "max_stack": 1, "icon_glyph": "▧",
		"description": "Violet-edged pages on silver hinges. The index lists spells nobody has cast yet.",
		"uses": ["Merchant Sale", "Spell Upgrade"] as Array[String], "usable": false, "effect": {},
	},
	"void_prism": {
		"id": "void_prism", "name": "Void Prism", "rarity": "epic", "category": "artifact",
		"value": 290, "weight": 1.7, "max_stack": 1, "icon_glyph": "△",
		"description": "Light goes in white and comes out as three colours: red, green and blue.",
		"uses": ["Merchant Sale", "Void Ward"] as Array[String], "usable": false, "effect": {},
	},
	# Legendary finds.
	"fractured_crown": {
		"id": "fractured_crown", "name": "Fractured Crown", "rarity": "legendary", "category": "relic",
		"value": 620, "weight": 3.0, "max_stack": 1, "icon_glyph": "♛",
		"description": "Old gold with amethyst teeth. Whoever wore it was obeyed by every door in the keep.",
		"uses": ["Merchant Sale", "Master Relic"] as Array[String], "usable": false, "effect": {},
	},
	"floppy_cipher": {
		"id": "floppy_cipher", "name": "The Floppy Cipher", "rarity": "legendary", "category": "artifact",
		"value": 750, "weight": 1.44, "max_stack": 1, "icon_glyph": "▣",
		"description": "A square golden seal, three and a half inches wide. Behind its sliding shutter, a whole world.",
		"uses": ["Merchant Sale", "Master Relic", "Ancient Knowledge"] as Array[String], "usable": false, "effect": {},
	},
	# Growing things, picked by hand.
	"twilight_cap": {
		"id": "twilight_cap", "name": "Twilight Cap Mushroom", "rarity": "common", "category": "forage",
		"value": 14, "weight": 0.25, "max_stack": 8, "icon_glyph": "♠",
		"description": "Opens at dusk, never at dawn. Tastes of pepper and rain, and mends small hurts.",
		"uses": ["Consume (+20 HP)", "Alchemy", "Camp Broth", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 20.0},
	},
	"moonveil_shroom": {
		"id": "moonveil_shroom", "name": "Moonveil Mushroom", "rarity": "uncommon", "category": "forage",
		"value": 38, "weight": 0.3, "max_stack": 6, "icon_glyph": "☾",
		"description": "Its pale veil brightens with the moon, even down here where no moon can reach.",
		"uses": ["Consume (+38 HP)", "Restorative Brew", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 38.0},
	},
	"silverleaf_herb": {
		"id": "silverleaf_herb", "name": "Silverleaf Herb", "rarity": "common", "category": "forage",
		"value": 18, "weight": 0.15, "max_stack": 10, "icon_glyph": "❧",
		"description": "Cool on a burn. Every leaf forks in two, and each of those forks in two again.",
		"uses": ["Consume (+24 HP)", "Healing Salve", "Herbalism", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 24.0},
	},
	"duskberry_cluster": {
		"id": "duskberry_cluster", "name": "Duskberries", "rarity": "common", "category": "forage",
		"value": 12, "weight": 0.2, "max_stack": 10, "icon_glyph": "⁂",
		"description": "Tart enough to wake the dead tired. They always grow in bunches of eight.",
		"uses": ["Consume (+10 HP, +35 Stamina)", "Trail Ration", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 10.0, "stamina": 35.0},
	},
	"starbloom_lily": {
		"id": "starbloom_lily", "name": "Starbloom Lily", "rarity": "rare", "category": "forage",
		"value": 75, "weight": 0.2, "max_stack": 5, "icon_glyph": "✺",
		"description": "It turns to face a star that is on no chart. Every lily picks the same one.",
		"uses": ["Potion Reagent", "Arcane Brew", "Merchant Sale"] as Array[String], "usable": false,
		"effect": {},
	},
	"aether_fern": {
		"id": "aether_fern", "name": "Glowing Aether Fern", "rarity": "epic", "category": "forage",
		"value": 145, "weight": 0.25, "max_stack": 4, "icon_glyph": "☘",
		"description": "Uncurls toward spellwork. Held to the ear, it hums the note of a waking staff.",
		"uses": ["Consume (+35 Mana)", "Mana Infusion", "Staff Focus", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"mana": 35.0},
	},
	"gloomroot_tuber": {
		"id": "gloomroot_tuber", "name": "Secluded Gloomroot", "rarity": "rare", "category": "forage",
		"value": 90, "weight": 0.45, "max_stack": 5, "icon_glyph": "♆",
		"description": "Dug from where no light goes, yet warm. Its veins blink slowly, one after another.",
		"uses": ["Consume (+25 HP, +20 Mana)", "Deep Tonic", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 25.0, "mana": 20.0},
	},
	# Treasures of the castle's upper floors.
	"oracle_codex_folio": {
		"id": "oracle_codex_folio", "name": "Oracle Codex Folio", "rarity": "rare", "category": "scroll",
		"value": 165, "weight": 0.8, "max_stack": 2, "icon_glyph": "▨",
		"description": "Loose leaves from the upper library. The forbidden part is in the margins, in haste.",
		"uses": ["Spell Study", "Spell Upgrade", "Merchant Sale"] as Array[String], "usable": false,
		"effect": {},
	},
	"astral_ward_grimoire": {
		"id": "astral_ward_grimoire", "name": "Astral Ward Grimoire", "rarity": "epic", "category": "scroll",
		"value": 310, "weight": 1.9, "max_stack": 1, "icon_glyph": "▩",
		"description": "The Oracle's own spellbook, warded shut. It asks who you are, and waits for the answer.",
		"uses": ["Ward Crafting", "Spell Upgrade", "Merchant Sale"] as Array[String], "usable": false,
		"effect": {},
	},
	"sector_zero_astrolabe": {
		"id": "sector_zero_astrolabe", "name": "Sector-Zero Astrolabe", "rarity": "legendary", "category": "artifact",
		"value": 620, "weight": 2.4, "max_stack": 1, "icon_glyph": "⊕",
		"description": "Gold rings round an empty middle. It charts no sky, only the place where all begins.",
		"uses": ["Master Relic", "Ancient Knowledge", "Merchant Sale"] as Array[String], "usable": false,
		"effect": {},
	},
	# Brewed at the Herbalist's Cauldron.
	"greater_salve": {
		"id": "greater_salve", "name": "Greater Herbal Salve", "rarity": "uncommon", "category": "consumable",
		"value": 68, "weight": 0.3, "max_stack": 5, "icon_glyph": "✚",
		"description": "Silverleaf and moonveil in warm wax. The wound closes along a perfectly straight line.",
		"uses": ["Apply (+65 HP)", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 65.0},
	},
	"trail_elixir": {
		"id": "trail_elixir", "name": "Trail Runner Elixir", "rarity": "uncommon", "category": "consumable",
		"value": 62, "weight": 0.25, "max_stack": 5, "icon_glyph": "➤",
		"description": "Sour, green and fizzing. For twenty seconds the road seems to do the running.",
		"uses": ["Drink (+100 Stamina)", "20 s Second Wind", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"stamina": 100.0, "stamina_buff_sec": 20.0},
	},
	"aether_draught": {
		"id": "aether_draught", "name": "Aether Mana Draught", "rarity": "rare", "category": "consumable",
		"value": 115, "weight": 0.3, "max_stack": 4, "icon_glyph": "◍",
		"description": "Fern sap over ground Miststone. It settles into even layers, however hard it is shaken.",
		"uses": ["Drink (+65 Mana)", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"mana": 65.0},
	},
	"deep_restorative": {
		"id": "deep_restorative", "name": "Deep Gloomroot Tonic", "rarity": "rare", "category": "consumable",
		"value": 140, "weight": 0.35, "max_stack": 4, "icon_glyph": "◑",
		"description": "Black as a cellar and warm as a hearth. It puts you back as you were a while ago.",
		"uses": ["Drink (+45 HP, +45 Mana)", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"heal": 45.0, "mana": 45.0},
	},
	"ward_charm": {
		"id": "ward_charm", "name": "Sanctuary Ward Charm", "rarity": "epic", "category": "consumable",
		"value": 185, "weight": 0.25, "max_stack": 3, "icon_glyph": "⬡",
		"description": "A lily pressed in Voidglass. Snap it, and for six breaths nothing is allowed in.",
		"uses": ["Break (6 s Aegis)", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"aegis_sec": 6.0},
	},
	# Forbidden scrolls. Each can be cast once, for no mana.
	"scroll_time_ward": {
		"id": "scroll_time_ward", "name": "Scroll of Time-Stop Ward", "rarity": "epic", "category": "scroll",
		"value": 260, "weight": 0.15, "max_stack": 2, "icon_glyph": "⧗",
		"description": "One word, written very small: WAIT. Everything that can hear it does.",
		"uses": ["Cast Once (0 Mana)", "Spell Study", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"scroll": "time_ward"},
	},
	"scroll_astral_recall": {
		"id": "scroll_astral_recall", "name": "Scroll of Astral Recall", "rarity": "rare", "category": "scroll",
		"value": 210, "weight": 0.15, "max_stack": 2, "icon_glyph": "⌂",
		"description": "It lists every place you have stood, newest first. Read the last line to go back.",
		"uses": ["Cast Once (0 Mana)", "Spell Study", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"scroll": "astral_recall"},
	},
	"scroll_chain_surge": {
		"id": "scroll_chain_surge", "name": "Scroll of Chain Surge", "rarity": "epic", "category": "scroll",
		"value": 280, "weight": 0.15, "max_stack": 2, "icon_glyph": "ϟ",
		"description": "The verse ends by telling you to read it again. The Academy burned every copy but this.",
		"uses": ["Cast Once (0 Mana)", "Spell Study", "Merchant Sale"] as Array[String], "usable": true,
		"effect": {"scroll": "chain_surge"},
	},
}

## `safe_slots` is the size of the soul-bound safe pocket. The materials go by their design names.
const SATCHELS: Array[Dictionary] = [
	{"name": "Patched Burlap Herb-Pouch", "slots": 8, "weight": 12.0, "safe_slots": 1,
		"upgrade_cost": 0, "upgrade_materials": {}},
	{"name": "Weathered Leather Messenger Satchel", "slots": 10, "weight": 16.0, "safe_slots": 1,
		"upgrade_cost": 0, "upgrade_materials": {}},
	{"name": "Buckled Archivist's Scroll-Satchel", "slots": 12, "weight": 21.0, "safe_slots": 2,
		"upgrade_cost": 280, "upgrade_materials": {"verdant_fragment": 2, "silverleaf_herb": 2}},
	{"name": "Runed Reliquary Field Pack", "slots": 16, "weight": 28.0, "safe_slots": 2,
		"upgrade_cost": 680, "upgrade_materials": {"aetherite_fragment": 2, "voidglass_fragment": 1, "starbloom_lily": 1}},
]
## What a new wizard carries.
const STARTING_SATCHEL := 1
## What every wizard can cast.
const STARTING_SPELLS: Array[String] = ["arcane_bolt", "aether_surge", "arcane_aegis"]
const MAX_STAFF_FOCUS := 3

## Chests, by the region they stand in, safest first. `drops` is [fewest, most] stacks,
## `items` gives each find its odds and the most that turn up together.
const CHESTS := {
	"sanctuary": {"drops": [2, 3], "items": {
		"frag_miststone": [26, 3], "pilgrim_bell": [22, 1], "ash_scroll": [18, 2], "moss_tonic": [18, 2],
		"mana_phial": [9, 1], "river_charm": [5, 1], "cobalt_mirror": [2, 1],
	}},
	"waystone_cove": {"drops": [2, 3], "items": {
		"river_charm": [24, 2], "mana_phial": [20, 2], "frag_miststone": [14, 3], "moss_tonic": [12, 1],
		"cobalt_mirror": [14, 1], "lapis_scroll": [8, 1], "frag_aetherite": [6, 1], "moonbone_idol": [2, 1],
	}},
	"root_hollow": {"drops": [2, 4], "items": {
		"frag_verdant_shard": [24, 3], "wax_grimoire": [18, 1], "mana_phial": [12, 2], "moss_tonic": [10, 2],
		"lapis_scroll": [12, 1], "aether_focus": [10, 1], "moonbone_idol": [8, 1], "orchid_codex": [4, 1],
		"fractured_crown": [2, 1],
	}},
	"citadel": {"drops": [3, 4], "items": {
		"frag_aetherite": [20, 2], "aether_focus": [14, 1], "lapis_scroll": [14, 1], "mana_phial": [12, 2],
		"void_prism": [11, 1], "orchid_codex": [10, 1], "frag_voidglass": [9, 1],
		"fractured_crown": [5, 1], "floppy_cipher": [3, 1], "frag_astral_heart": [2, 1],
	}},
}

const PROFILE_FOLDER := "1.44Floppy"
const PROFILE_FILE := "expedition_profile.json"


## The catalog's id for an item, whichever way it was spelled.
static func canonical_id(item_id: String) -> String:
	return DESIGN_NAMES.get(item_id, item_id)


## The catalog entry, or {} if there is none.
static func get_item(item_id: String) -> Dictionary:
	return ITEMS.get(canonical_id(item_id), {})


## What a merchant pays, 0 for something unknown.
static func sell_price(item_id: String, qty := 1) -> int:
	var item := get_item(item_id)
	if item.is_empty():
		return 0
	return roundi(item.value * RARITIES[item.rarity].sell_mult) * maxi(qty, 0)


## Everything that grows wild, in catalog order.
static func get_forage_items() -> Array[String]:
	var found: Array[String] = []
	for id: String in ITEMS:
		if ITEMS[id].category == "forage":
			found.append(id)
	return found


## Can a thief take it out of the satchel? False for something unknown.
static func is_stealable(item_id: String) -> bool:
	return ITEMS.has(item_id) and ITEMS[item_id].category in STEALABLE


## Two to four different finds, each {item_id, qty}. The same rng state gives the same chest.
## `tier` is a region id. An unknown one gives an empty chest.
static func roll_chest_loot(tier: String, rng: RandomNumberGenerator) -> Array[Dictionary]:
	var loot: Array[Dictionary] = []
	if not CHESTS.has(tier):
		return loot
	var chest: Dictionary = CHESTS[tier]
	var pool: Dictionary = chest.items.duplicate()
	for k in rng.randi_range(chest.drops[0], chest.drops[1]):
		var total := 0
		for id: String in pool:
			total += pool[id][0]
		var pick := rng.randi_range(1, total)
		for id: String in pool:
			pick -= pool[id][0]
			if pick <= 0:
				loot.append({"item_id": id, "qty": rng.randi_range(1, pool[id][1])})
				pool.erase(id)
				break
	return loot


## Runtime data lives in the user's local app data, never beside the project.
static func default_profile_path() -> String:
	var base := OS.get_environment("LOCALAPPDATA")
	if base.is_empty():
		base = OS.get_user_data_dir()
	return base.replace("\\", "/").path_join(PROFILE_FOLDER).path_join(PROFILE_FILE)


## Gold, stash, satchel, spells and standing, kept from one expedition to the next.
## Every change is saved at once. With `persist` off it neither reads nor writes a file.
class ExpeditionLedger extends RefCounted:
	## An inner class only reaches the functions out there by way of the script.
	const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
	## 2 added the safe pocket, spells, staff focus and standing. A version 1 file reads as new there.
	const VERSION := 2

	var gold := 0
	var expeditions_completed := 0
	## item_id -> qty, never zero.
	var stash := {}
	## Index into SATCHELS. Change it with set_satchel_tier() so it is saved.
	var satchel_tier := STARTING_SATCHEL
	## A copy of the satchel's safe pocket: [{item_id, qty}]. Change it with set_safe_pocket().
	var safe_pocket: Array[Dictionary] = []
	var unlocked_spells: Array[String] = STARTING_SPELLS.duplicate()
	## 0 is a bare staff.
	var staff_focus_tier := 0
	## What CozyReputation.to_dict() gave, {} for a stranger.
	var oracle_reputation := {}
	var persist: bool
	var profile_path: String

	func _init(p_persist := true, p_path := "") -> void:
		persist = p_persist
		profile_path = p_path if not p_path.is_empty() else Economy.default_profile_path()
		load_profile()

	## Moves all that the satchel holds into the stash and empties it. Gold comes from selling.
	## Call it once per extraction: an empty satchel still counts as an expedition.
	## The safe pocket is not banked. It stays with the wizard, and is remembered as it is now.
	func bank_expedition(inventory: RefCounted) -> Dictionary:
		var count := 0
		var value := 0
		for stack: Dictionary in inventory.snapshot():
			if stack.is_empty():
				continue
			stash[stack.item_id] = stash.get(stack.item_id, 0) + stack.qty
			count += stack.qty
			value += Economy.sell_price(stack.item_id, stack.qty)
		inventory.clear()
		if "safe_pocket" in inventory:
			safe_pocket = inventory.safe_pocket.duplicate(true)
		expeditions_completed += 1
		return {"items_secured": count, "estimated_value": value, "total_gold": gold,
			"total_stash_value": stash_value(), "saved": save_profile()}

	## Sells up to `qty`. Returns {sold, earned, total_gold}.
	func sell_item(item_id: String, qty := 1) -> Dictionary:
		var sold := clampi(qty, 0, stash.get(item_id, 0))
		var earned := Economy.sell_price(item_id, sold)
		if sold > 0:
			stash[item_id] -= sold
			if stash[item_id] == 0:
				stash.erase(item_id)
			gold += earned
			save_profile()
		return {"sold": sold, "earned": earned, "total_gold": gold}

	## Sells the lot. Returns {sold, earned, total_gold}.
	func sell_all_stash() -> Dictionary:
		var sold := 0
		for id: String in stash:
			sold += stash[id]
		var earned := stash_value()
		if sold > 0:
			stash.clear()
			gold += earned
			save_profile()
		return {"sold": sold, "earned": earned, "total_gold": gold}

	func stash_value() -> int:
		var value := 0
		for id: String in stash:
			value += Economy.sell_price(id, stash[id])
		return value

	func count_in_stash(item_id: String) -> int:
		return stash.get(Economy.canonical_id(item_id), 0)

	## Something unknown, or none of it, is ignored.
	func add_to_stash(item_id: String, qty: int) -> void:
		var id := Economy.canonical_id(item_id)
		if ITEMS.has(id) and qty > 0:
			stash[id] = stash.get(id, 0) + qty
			save_profile()

	## All of `qty` or nothing.
	func remove_from_stash(item_id: String, qty: int) -> bool:
		return qty > 0 and consume_stash_items({item_id: qty})

	## `req` is {item_id: qty}. True if the stash holds all of it.
	func has_stash_items(req: Dictionary) -> bool:
		var needs := _needs(req)
		return needs.keys().all(func(id: String) -> bool: return needs[id] >= 0 and count_in_stash(id) >= needs[id])

	## Takes the whole of `req`, or nothing at all if any is missing.
	func consume_stash_items(req: Dictionary) -> bool:
		if not has_stash_items(req):
			return false
		var needs := _needs(req)
		for id: String in needs:
			if needs[id] > 0:
				stash[id] -= needs[id]
				if stash[id] == 0:
					stash.erase(id)
		save_profile()
		return true

	## False, and nothing is spent, if there is too little.
	func spend_gold(amount: int) -> bool:
		if amount < 0 or amount > gold:
			return false
		gold -= amount
		save_profile()
		return true

	func set_satchel_tier(tier: int) -> void:
		satchel_tier = clampi(tier, 0, SATCHELS.size() - 1)
		save_profile()

	## Takes the satchel's `safe_pocket`. Cheap to call whenever the satchel changes: it saves
	## only if the pocket did.
	func set_safe_pocket(stacks: Array[Dictionary]) -> void:
		if stacks != safe_pocket:
			safe_pocket = stacks.duplicate(true)
			save_profile()

	## Written beside the profile first, so a crash midway leaves one good copy.
	func save_profile() -> bool:
		if not persist:
			return false
		if DirAccess.make_dir_recursive_absolute(profile_path.get_base_dir()) != OK:
			return false
		var fresh := profile_path + ".tmp"
		var file := FileAccess.open(fresh, FileAccess.WRITE)
		if file == null:
			return false
		var written := file.store_string(JSON.stringify({"version": VERSION, "gold": gold,
			"expeditions_completed": expeditions_completed, "satchel_tier": satchel_tier, "stash": stash,
			"safe_pocket": safe_pocket, "unlocked_spells": unlocked_spells, "staff_focus_tier": staff_focus_tier,
			"oracle_reputation": oracle_reputation}, "\t"))
		file.close()
		return written and DirAccess.rename_absolute(fresh, profile_path) == OK

	## False if there was nothing usable to read, and then nothing changes.
	## An unreadable profile is set aside as .bad rather than saved over.
	func load_profile() -> bool:
		if not persist:
			return false
		for path: String in [profile_path, profile_path + ".tmp"]:
			if not FileAccess.file_exists(path):
				continue
			var json := JSON.new()
			if json.parse(FileAccess.get_file_as_string(path)) == OK and json.data is Dictionary:
				_restore(json.data)
				return true
			DirAccess.rename_absolute(path, path + ".bad")
		return false

	func _restore(data: Dictionary) -> void:
		gold = _whole(data.get("gold"))
		expeditions_completed = _whole(data.get("expeditions_completed"))
		satchel_tier = mini(_whole(data.get("satchel_tier", STARTING_SATCHEL)), SATCHELS.size() - 1)
		stash = {}
		var kept: Variant = data.get("stash")
		if kept is Dictionary:
			for id: String in kept:
				if ITEMS.has(id) and _whole(kept[id]) > 0:
					stash[id] = _whole(kept[id])
		_restore_pocket(data.get("safe_pocket"))
		unlocked_spells = STARTING_SPELLS.duplicate()
		var spells: Variant = data.get("unlocked_spells")
		if spells is Array:
			for spell: Variant in spells:
				if spell is String and not spell.is_empty() and not spell in unlocked_spells:
					unlocked_spells.append(spell)
		staff_focus_tier = mini(_whole(data.get("staff_focus_tier")), MAX_STAFF_FOCUS)
		var standing: Variant = data.get("oracle_reputation")
		oracle_reputation = standing.duplicate(true) if standing is Dictionary else {}

	## What the pocket has no room for goes in the stash rather than getting lost.
	func _restore_pocket(stacks: Variant) -> void:
		safe_pocket = []
		if not stacks is Array:
			return
		for stack: Variant in stacks:
			if not stack is Dictionary or not stack.get("item_id") is String or not ITEMS.has(stack.item_id):
				continue
			var qty := _whole(stack.get("qty"))
			var fits := 0
			if safe_pocket.size() < SATCHELS[satchel_tier].safe_slots:
				fits = mini(qty, ITEMS[stack.item_id].max_stack)
			if fits > 0:
				safe_pocket.append({"item_id": stack.item_id, "qty": fits})
			if qty > fits:
				stash[stack.item_id] = stash.get(stack.item_id, 0) + qty - fits

	## `req` by catalog id, so an item asked for under two names is counted once.
	static func _needs(req: Dictionary) -> Dictionary:
		var needs := {}
		for id: String in req:
			var known := Economy.canonical_id(id)
			needs[known] = needs.get(known, 0) + int(req[id])
		return needs

	## JSON has only floats, and a file edited by hand may hold anything.
	static func _whole(value: Variant) -> int:
		return int(clampf(value, 0.0, 1e12)) if value is float or value is int else 0
