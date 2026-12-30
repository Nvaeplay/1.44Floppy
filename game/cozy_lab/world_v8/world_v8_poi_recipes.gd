class_name WorldV8PoiRecipes
extends RefCounted
## What dresses the 1,600 m Moonlit Basin: 16 POI blueprints, roadside pockets, biome scatter
## and where things live. Pure data and pure functions: no nodes, no files opened to place
## anything, and the same answer every time.
##
## +X is east, +Z is south, metres, as in cozy_layout.gd. Biome ids, hubs, heights and threat
## tiers are those of docs/phase8_bright_sands_scale and render_1600m_map.py. Heights, slope,
## water and roads belong to the terrain. Whoever places these recipes drops scatter that lands
## on a road, in water or on a cliff, but slides a pocket to the nearest good ground (24 m is
## enough), because dropping it would leave a dark gap.
##
## A placed prop is [asset, compass bearing from the middle, metres out, extra turn], degrees
## clockwise from north. With no extra turn its front (+Z) faces the middle.
##
## Asset keys are file names, so a pack that is not built yet is simply not on_disk().

const BASE := "res://cozy_lab/assets/"
const HALF := 800.0
const CHUNK := 64.0
const CHUNKS := 25
const SEED := 1440

## Rule of the 35 metres: no spot is farther than this from a lit pocket.
const POCKET_RULE := 35.0
## Pockets stand on a honeycomb this wide, each nudged by at most POCKET_NUDGE.
## POCKET_STEP / sqrt(3) + POCKET_NUDGE stays under POCKET_RULE, so the rule holds by itself.
const POCKET_STEP := 52.0
const POCKET_NUDGE := 4.9
## Nothing tall or bushy grows this near a pocket's lamp.
const POCKET_CLEAR := 7.0
## Its props reach no farther than this.
const POCKET_SPREAD := 6.0

## Most of each kind in one chunk. The verifier counts all 625 chunks against it.
const CHUNK_BUDGET := {"canopy": 88, "undergrowth": 220, "rocks": 24, "flowers": 64, "forage": 4, "pockets": 4}
## Local lights lent to the nearest lamps. None casts a shadow.
const LIGHT_POOL := 8

## Hero, mid and beacon ranges in metres from the eye. The nearest edge of a 5 x 5 chunk window
## is 128 m away, 122 m with the streamer's 6 m of hold, so every fade has to be over by then.
const TIERS := {
	"cell": 32.0,             ## Side of a hero MultiMesh. A MultiMesh has one LOD for all its copies.
	"full_to": 8.0,           ## Unreduced mesh up to here.
	"hero_to": 48.0,          ## Full materials, props, undergrowth and shadows up to here.
	"flowers_to": 32.0,
	"mid_to": 120.0,          ## One-surface silhouettes, one MultiMesh per chunk and asset.
	"hero_share": 0.5,        ## Triangles left at each step, from ImporterMesh.generate_lods().
	"mid_share": 0.22,
}

## The terrain prototype (world_v8_layout.gd) names and places its sixteen lands differently.
## This lends each of its lands the scatter and pockets that suit it best.
const LAYOUT_BIOMES := {
	"sanctuary_heart": "sanctuary", "citadel_massif": "citadel", "starlit_moor": "oracle_highlands",
	"briarwood_deep": "briar_deep", "windmill_ridge": "windmill_terrace", "alpine_observatory": "observatory_ridge",
	"moonfall_crypts": "sunken_crypts", "goblin_warrens": "root_hollow", "frostpine_reach": "observatory_ridge",
	"amethyst_terraces": "crystal_mines", "lantern_orchard": "herbalist_valley", "ember_downs": "floppy_badlands",
	"drowned_mere": "sunken_ruins",
}

## Folders whose models never dress the world, and why.
const NOT_DRESSING := {
	"backpacks_gear": "worn by the wizard",
	"outfits_cosmetics": "worn by the wizard",
	"weapons_foci": "held or looted",
	"spell_vfx": "spawned by spells, apart from the rune ring and the rift",
	"backpack_v2": "worn by the wizard",
	"wizard_v2": "the player",
}

## Asset key -> [folder, half its widest side, height].
const ASSETS := {
	# models_v2
	"camp_lantern_v2": ["models_v2", 0.56, 2.8],
	"castle_balcony_overhang_v2": ["models_v2", 2.45, 4.39],
	"castle_banner_v2": ["models_v2", 0.55, 2.8],
	"castle_bookshelf_v2": ["models_v2", 1.2, 3.75],
	"castle_chandelier_v2": ["models_v2", 1.3, 1.6],
	"castle_cliff_turret_v2": ["models_v2", 2.42, 13.5],
	"castle_mountain_envelope_v2": ["models_v2", 12.95, 22],
	"castle_reliquary_chest_v2": ["models_v2", 0.57, 0.85],
	"castle_rock_interior_v2": ["models_v2", 9.98, 12.58],
	"castle_scrying_orb_v2": ["models_v2", 1.5, 3.6],
	"crystal_formation_v2": ["models_v2", 0.65, 1.8],
	"forage_berry_bush_v2": ["models_v2", 0.53, 0.85],
	"forage_herb_flower_v2": ["models_v2", 0.35, 0.6],
	"forage_mushroom_v2": ["models_v2", 0.38, 0.65],
	"goblin_aggressive_v2": ["models_v2", 0.56, 0.95],
	"goblin_burrow_v2": ["models_v2", 1.1, 1.35],
	"goblin_scavenger_v2": ["models_v2", 0.43, 1.04],
	"goblin_thief_v2": ["models_v2", 0.43, 0.95],
	"oracle_scholar_v2": ["models_v2", 0.55, 1.97],
	"oracle_warden_v2": ["models_v2", 0.63, 1.9],
	"outpost_shack_v2": ["models_v2", 1.9, 4.6],
	"ruin_arch_v2": ["models_v2", 2.1, 3.8],
	"sanctuary_alchemy_cauldron": ["models_v2", 1.01, 2.1],
	"sanctuary_spell_lectern": ["models_v2", 0.8, 2.3],
	"sanctuary_tailor_stall": ["models_v2", 1.4, 2.7],
	"tree_hero_v2": ["models_v2", 3.4, 7.5],
	"waystone_gateway_v2": ["models_v2", 2.2, 4.8],
	# models_v3
	"citadel_v3_cavern_vestibule": ["models_v3", 13.13, 12.18],
	"citadel_v3_exterior_facade": ["models_v3", 37.9, 61.54],
	"citadel_v3_interior_shell": ["models_v3", 44.18, 22.85],
	"citadel_v3_mountain_massif": ["models_v3", 45.79, 43.69],
	"sanctuary_compass_hearth_v3": ["models_v3", 1.8, 2.79],
	# models_v4_pack/buildings
	"bldg_goblin_scrap_hut_v4": ["models_v4_pack/buildings", 1.89, 2.88],
	"bldg_herbalist_cottage_v4": ["models_v4_pack/buildings", 2.95, 5.06],
	"bldg_shrine_gazebo_v4": ["models_v4_pack/buildings", 2.28, 4.39],
	"bldg_watchtower_ruin_v4": ["models_v4_pack/buildings", 1.99, 6.32],
	"bldg_wayfarer_tent_v4": ["models_v4_pack/buildings", 1.91, 2.96],
	# models_v4_pack/cavern
	"cavern_crystal_arch_v4": ["models_v4_pack/cavern", 2.16, 3.98],
	"cavern_mine_cart_v4": ["models_v4_pack/cavern", 1, 1.24],
	"cavern_rune_bridge_v4": ["models_v4_pack/cavern", 2.39, 1.38],
	"cavern_stalagmite_spire_v4": ["models_v4_pack/cavern", 1.1, 3.62],
	"cavern_suspended_cage_v4": ["models_v4_pack/cavern", 0.45, 2.6],
	"cavern_treasure_pile_v4": ["models_v4_pack/cavern", 0.97, 1.08],
	# models_v4_pack/citadel
	"citadel_alchemy_desk_v4": ["models_v4_pack/citadel", 1, 1.3],
	"citadel_brazier_stand_v4": ["models_v4_pack/citadel", 0.43, 1.65],
	"citadel_orrery_v4": ["models_v4_pack/citadel", 0.9, 2.5],
	"citadel_tapestry_frame_v4": ["models_v4_pack/citadel", 0.79, 3.19],
	"citadel_throne_chair_v4": ["models_v4_pack/citadel", 0.53, 2.18],
	"citadel_weapon_rack_v4": ["models_v4_pack/citadel", 0.88, 2.1],
	# models_v4_pack/companions_units
	"comp_sporeling_sprite_v4": ["models_v4_pack/companions_units", 0.46, 0.95],
	"comp_wizard_cat_v4": ["models_v4_pack/companions_units", 0.37, 0.74],
	"enemy_grimoire_mimic_v4": ["models_v4_pack/companions_units", 0.49, 1.11],
	"enemy_voidglass_knight_v4": ["models_v4_pack/companions_units", 0.69, 2.1],
	"fauna_lunar_moth_v4": ["models_v4_pack/companions_units", 0.66, 1.15],
	"npc_alchemist_elder_v4": ["models_v4_pack/companions_units", 0.39, 1.65],
	# models_v4_pack/cove
	"cove_fishing_shrine_v4": ["models_v4_pack/cove", 1.31, 2.56],
	"cove_floating_buoy_v4": ["models_v4_pack/cove", 0.66, 2.4],
	"cove_lighthouse_beacon_v4": ["models_v4_pack/cove", 1.23, 5.33],
	"cove_sunken_ship_rib_v4": ["models_v4_pack/cove", 1.89, 1.96],
	"cove_waterwheel_mill_v4": ["models_v4_pack/cove", 1.44, 3.01],
	"cove_wizard_rowboat_v4": ["models_v4_pack/cove", 1.72, 1.05],
	# models_v4_pack/creatures_gear
	"hacker_phantom_v4": ["models_v4_pack/creatures_gear", 0.7, 2.08],
	"skeleton_sentinel_v4": ["models_v4_pack/creatures_gear", 0.64, 1.87],
	"wisp_lantern_familiar_v4": ["models_v4_pack/creatures_gear", 0.47, 1.35],
	"wizard_hat_relic_v4": ["models_v4_pack/creatures_gear", 0.39, 0.74],
	"wizard_staff_aetherite_v4": ["models_v4_pack/creatures_gear", 0.22, 2],
	# models_v4_pack/crypt_gothic
	"crypt_bell_archway_v4": ["models_v4_pack/crypt_gothic", 1.35, 3.79],
	"crypt_gothic_mausoleum_v4": ["models_v4_pack/crypt_gothic", 1.65, 3.81],
	"crypt_headstone_cluster_v4": ["models_v4_pack/crypt_gothic", 1.21, 1.7],
	"crypt_iron_candelabra_v4": ["models_v4_pack/crypt_gothic", 0.43, 1.93],
	"crypt_sarcophagus_v4": ["models_v4_pack/crypt_gothic", 1.15, 1.12],
	"crypt_soul_lantern_post_v4": ["models_v4_pack/crypt_gothic", 0.51, 3.15],
	# models_v4_pack/enemies_goblins
	"enemy_goblin_bomber_v4": ["models_v4_pack/enemies_goblins", 0.34, 1.18],
	"enemy_goblin_brute_v4": ["models_v4_pack/enemies_goblins", 0.96, 1.72],
	"enemy_goblin_king_v4": ["models_v4_pack/enemies_goblins", 0.8, 1.78],
	"enemy_goblin_rat_rider_v4": ["models_v4_pack/enemies_goblins", 0.92, 1.55],
	"enemy_goblin_shaman_v4": ["models_v4_pack/enemies_goblins", 0.61, 1.38],
	"enemy_goblin_trapper_v4": ["models_v4_pack/enemies_goblins", 0.61, 1.15],
	# models_v4_pack/enemies_hacker
	"enemy_bit_crawler_v4": ["models_v4_pack/enemies_hacker", 0.63, 0.74],
	"enemy_checksum_mimic_v4": ["models_v4_pack/enemies_hacker", 0.67, 2.34],
	"enemy_cipher_shade_v4": ["models_v4_pack/enemies_hacker", 0.74, 2.06],
	"enemy_hex_hound_v4": ["models_v4_pack/enemies_hacker", 0.88, 1.15],
	"enemy_sector_warden_v4": ["models_v4_pack/enemies_hacker", 1.1, 2.24],
	"enemy_syntax_gargoyle_v4": ["models_v4_pack/enemies_hacker", 0.97, 1.87],
	# models_v4_pack/enemies_oracle_wilds
	"enemy_briar_treant_v4": ["models_v4_pack/enemies_oracle_wilds", 0.95, 2.55],
	"enemy_crystal_basilisk_v4": ["models_v4_pack/enemies_oracle_wilds", 1.17, 1.07],
	"enemy_fen_stalker_v4": ["models_v4_pack/enemies_oracle_wilds", 0.62, 2.25],
	"enemy_library_sentinel_v4": ["models_v4_pack/enemies_oracle_wilds", 0.77, 2.05],
	"enemy_moonfall_lich_v4": ["models_v4_pack/enemies_oracle_wilds", 0.7, 2.1],
	"enemy_oracle_inquisitor_v4": ["models_v4_pack/enemies_oracle_wilds", 0.71, 2.1],
	# models_v4_pack/garden_alchemy
	"garden_alembic_still_v4": ["models_v4_pack/garden_alchemy", 0.75, 1.82],
	"garden_bee_skep_hive_v4": ["models_v4_pack/garden_alchemy", 0.55, 1.56],
	"garden_glass_terrarium_v4": ["models_v4_pack/garden_alchemy", 0.78, 2.09],
	"garden_herb_drying_rack_v4": ["models_v4_pack/garden_alchemy", 0.96, 1.99],
	"garden_raised_herb_bed_v4": ["models_v4_pack/garden_alchemy", 1.2, 1.05],
	"garden_wheelbarrow_kit_v4": ["models_v4_pack/garden_alchemy", 0.9, 0.97],
	# models_v4_pack/goblin_camp
	"goblin_burrow_door_v4": ["models_v4_pack/goblin_camp", 1.13, 2.21],
	"goblin_loot_cart_v4": ["models_v4_pack/goblin_camp", 1.01, 1.32],
	"goblin_scrap_barricade_v4": ["models_v4_pack/goblin_camp", 1.61, 1.68],
	"goblin_snare_trap_v4": ["models_v4_pack/goblin_camp", 1.15, 1.57],
	"goblin_stew_cauldron_v4": ["models_v4_pack/goblin_camp", 0.9, 1.46],
	"goblin_totem_pole_v4": ["models_v4_pack/goblin_camp", 0.61, 3.4],
	# models_v4_pack/hacker_lore
	"hacker_data_shrine_v4": ["models_v4_pack/hacker_lore", 1.06, 2.99],
	"hacker_floppy_monolith_v4": ["models_v4_pack/hacker_lore", 1.22, 3.59],
	"hacker_glitch_crystal_v4": ["models_v4_pack/hacker_lore", 0.97, 2.3],
	"hacker_relic_crate_v4": ["models_v4_pack/hacker_lore", 0.66, 1],
	"hacker_terminal_lectern_v4": ["models_v4_pack/hacker_lore", 0.62, 1.84],
	"hacker_ward_pylon_v4": ["models_v4_pack/hacker_lore", 0.52, 3.4],
	# models_v4_pack/horizon_landmarks
	"landmark_crystal_geyser_v4": ["models_v4_pack/horizon_landmarks", 1.87, 4.57],
	"landmark_floating_obelisk_v4": ["models_v4_pack/horizon_landmarks", 1.53, 6.42],
	"landmark_lunar_arch_v4": ["models_v4_pack/horizon_landmarks", 3.2, 5.78],
	"landmark_waystone_tier2_v4": ["models_v4_pack/horizon_landmarks", 1.91, 5.44],
	"landmark_windmill_tower_v4": ["models_v4_pack/horizon_landmarks", 2.36, 7.17],
	# models_v4_pack/legendary_bosses
	"boss_amethyst_wyrm_v4": ["models_v4_pack/legendary_bosses", 2.1, 2.8],
	"boss_astral_archon_v4": ["models_v4_pack/legendary_bosses", 1.45, 2.9],
	"boss_fen_bog_titan_v4": ["models_v4_pack/legendary_bosses", 2.29, 2.7],
	"boss_goblin_scrap_walker_v4": ["models_v4_pack/legendary_bosses", 1.7, 2.9],
	"boss_hacker_avatar_v4": ["models_v4_pack/legendary_bosses", 1.24, 3.2],
	# models_v4_pack/modular_kits
	"kit_gothic_fence_v4": ["models_v4_pack/modular_kits", 1.62, 1.81],
	"kit_ivy_lantern_trellis_v4": ["models_v4_pack/modular_kits", 1.56, 3.16],
	"kit_market_clutter_cluster_v4": ["models_v4_pack/modular_kits", 1.2, 1.42],
	"kit_mossy_stone_wall_v4": ["models_v4_pack/modular_kits", 1.81, 1.39],
	"kit_sanctuary_arch_gate_v4": ["models_v4_pack/modular_kits", 2.01, 4.42],
	"kit_stepping_stones_boulders_v4": ["models_v4_pack/modular_kits", 1.84, 1.63],
	# models_v4_pack/monsters_2
	"fauna_crystal_fox_v4": ["models_v4_pack/monsters_2", 0.67, 0.9],
	"fauna_moon_owl_v4": ["models_v4_pack/monsters_2", 0.4, 1.05],
	"monster_fen_slime_king_v4": ["models_v4_pack/monsters_2", 0.77, 1.3],
	"monster_glitch_wraith_v4": ["models_v4_pack/monsters_2", 0.64, 2.15],
	"monster_mimic_chest_v4": ["models_v4_pack/monsters_2", 0.67, 1.15],
	"monster_moss_golem_v4": ["models_v4_pack/monsters_2", 1.09, 2.35],
	# models_v4_pack/monuments
	"statue_gargoyle_perch_v4": ["models_v4_pack/monuments", 0.75, 2.58],
	"statue_lunar_sundial_v4": ["models_v4_pack/monuments", 1.3, 2.2],
	"statue_owl_fountain_v4": ["models_v4_pack/monuments", 1.7, 3.46],
	"statue_sunken_guardian_v4": ["models_v4_pack/monuments", 1.62, 3.58],
	"statue_three_wizards_v4": ["models_v4_pack/monuments", 1.4, 4.19],
	# models_v4_pack/mountain_highlands
	"mtn_crystal_spire_crag_v4": ["models_v4_pack/mountain_highlands", 1.6, 5],
	"mtn_moonflower_clump_v4": ["models_v4_pack/mountain_highlands", 0.95, 1.1],
	"mtn_observatory_telescope_v4": ["models_v4_pack/mountain_highlands", 1, 2.3],
	"mtn_rope_bridge_span_v4": ["models_v4_pack/mountain_highlands", 2.7, 1.8],
	"mtn_stone_cairn_shrine_v4": ["models_v4_pack/mountain_highlands", 0.7, 2.2],
	"mtn_twisted_cypress_v4": ["models_v4_pack/mountain_highlands", 2.1, 5.6],
	# models_v4_pack/npcs_fauna
	"fauna_fen_glow_toad_v4": ["models_v4_pack/npcs_fauna", 0.45, 0.72],
	"fauna_lantern_stag_v4": ["models_v4_pack/npcs_fauna", 1.08, 2.35],
	"goblin_tinkerer_v4": ["models_v4_pack/npcs_fauna", 0.53, 1.15],
	"npc_tailor_quartermaster_v4": ["models_v4_pack/npcs_fauna", 0.55, 1.68],
	"wizard_astromancer_v4": ["models_v4_pack/npcs_fauna", 0.6, 1.82],
	"wizard_herbalist_v4": ["models_v4_pack/npcs_fauna", 0.58, 1.72],
	# models_v4_pack/relics
	"relic_astral_grimoire_v4": ["models_v4_pack/relics", 0.37, 0.63],
	"relic_floppy_cipher_v4": ["models_v4_pack/relics", 0.35, 0.76],
	"relic_forbidden_scrolls_v4": ["models_v4_pack/relics", 0.37, 0.39],
	"relic_fractured_crown_v4": ["models_v4_pack/relics", 0.31, 0.67],
	"relic_potion_trio_v4": ["models_v4_pack/relics", 0.43, 0.47],
	"relic_sector_zero_astrolabe_v4": ["models_v4_pack/relics", 0.26, 0.75],
	"relic_voidglass_focus_stand_v4": ["models_v4_pack/relics", 0.45, 0.85],
	# models_v4_pack/sanctuary
	"sanctuary_notice_board_v4": ["models_v4_pack/sanctuary", 0.94, 2.31],
	"sanctuary_potion_rack_v4": ["models_v4_pack/sanctuary", 0.83, 2.11],
	"sanctuary_signpost_v4": ["models_v4_pack/sanctuary", 0.49, 2.7],
	"sanctuary_supply_wagon_v4": ["models_v4_pack/sanctuary", 1.26, 1.96],
	"sanctuary_well_v4": ["models_v4_pack/sanctuary", 1.1, 2.97],
	"sanctuary_wood_bench_v4": ["models_v4_pack/sanctuary", 0.95, 1],
	# models_v4_pack/scholar_clutter
	"clutter_arcane_hourglass_v4": ["models_v4_pack/scholar_clutter", 0.32, 1.13],
	"clutter_bard_instruments_v4": ["models_v4_pack/scholar_clutter", 0.45, 1.07],
	"clutter_book_stacks_v4": ["models_v4_pack/scholar_clutter", 0.47, 0.69],
	"clutter_crystal_scales_v4": ["models_v4_pack/scholar_clutter", 0.42, 0.74],
	"clutter_map_table_v4": ["models_v4_pack/scholar_clutter", 1.01, 1.08],
	"clutter_tea_service_v4": ["models_v4_pack/scholar_clutter", 0.42, 0.5],
	# models_v4_pack/spell_vfx
	"vfx_hacker_ascii_rift_v4": ["models_v4_pack/spell_vfx", 1.2, 3.2],
	"vfx_waystone_rune_ring_v4": ["models_v4_pack/spell_vfx", 1.5, 0.45],
	# models_v4_pack/tavern_inn
	"tavern_bunk_cot_v4": ["models_v4_pack/tavern_inn", 1.03, 1],
	"tavern_keg_bar_v4": ["models_v4_pack/tavern_inn", 1.15, 1.9],
	"tavern_moon_clock_v4": ["models_v4_pack/tavern_inn", 0.42, 2.45],
	"tavern_round_table_v4": ["models_v4_pack/tavern_inn", 0.8, 1.04],
	"tavern_rug_cushion_set_v4": ["models_v4_pack/tavern_inn", 1.2, 0.53],
	"tavern_stone_hearth_v4": ["models_v4_pack/tavern_inn", 1.1, 2.57],
	# models_v4_pack/trees_flora
	"flora_fen_reeds_lilies_v4": ["models_v4_pack/trees_flora", 1.3, 1.5],
	"flora_glow_fungi_cluster_v4": ["models_v4_pack/trees_flora", 0.9, 1.1],
	"flora_woodland_fern_shrub_v4": ["models_v4_pack/trees_flora", 1, 1.2],
	"tree_aether_crystal_v4": ["models_v4_pack/trees_flora", 2, 5.8],
	"tree_marsh_willow_v4": ["models_v4_pack/trees_flora", 2.7, 6],
	"tree_moor_pine_v4": ["models_v4_pack/trees_flora", 1.46, 7.2],
	"tree_twilight_oak_v4": ["models_v4_pack/trees_flora", 2.6, 6.5],
	# models_v4_pack/vehicles_mounts
	"veh_aether_skiff_v4": ["models_v4_pack/vehicles_mounts", 1.93, 2.38],
	"veh_broomstick_rack_v4": ["models_v4_pack/vehicles_mounts", 0.99, 1.78],
	"veh_crystal_sled_v4": ["models_v4_pack/vehicles_mounts", 1.42, 1.3],
	"veh_pack_mule_v4": ["models_v4_pack/vehicles_mounts", 1.08, 1.66],
	"veh_wizard_caravan_v4": ["models_v4_pack/vehicles_mounts", 2.26, 3.05],
	# models_v4_pack/wilderness
	"briar_gnarled_stump_v4": ["models_v4_pack/wilderness", 1.66, 2.41],
	"fen_wooden_dock_v4": ["models_v4_pack/wilderness", 2.14, 1.91],
	"moor_stone_bridge_v4": ["models_v4_pack/wilderness", 2.57, 1.6],
	"ruin_broken_pillar_v4": ["models_v4_pack/wilderness", 1.44, 3.79],
	"ruin_stone_obelisk_v4": ["models_v4_pack/wilderness", 0.89, 4.61],
	"wild_campfire_ring_v4": ["models_v4_pack/wilderness", 1.23, 1.6],
	# models_v4_pack/wizard_tower
	"tower_alchemy_hearth_v4": ["models_v4_pack/wizard_tower", 0.99, 2.16],
	"tower_enchanting_anvil_v4": ["models_v4_pack/wizard_tower", 0.71, 1.38],
	"tower_familiar_corner_v4": ["models_v4_pack/wizard_tower", 0.72, 1.62],
	"tower_outfit_wardrobe_v4": ["models_v4_pack/wizard_tower", 0.95, 2.35],
	"tower_spiral_stair_mod_v4": ["models_v4_pack/wizard_tower", 1.22, 3.22],
	"tower_stained_glass_arch_v4": ["models_v4_pack/wizard_tower", 0.95, 3.58],
}


## What gives light: asset -> [lamp height, energy, reach, colour]. Every other glow is only
## emissive. Amber marks a safe hand; teal and green never count toward the rule.
const LAMPS := {
	"camp_lantern_v2": [2.2, 2.2, 9.0, Color("ffb040")],
	"sanctuary_compass_hearth_v3": [1.4, 3.0, 12.0, Color("ffa030")],
	"wild_campfire_ring_v4": [0.8, 2.6, 10.0, Color("ff8a2a")],
	"citadel_brazier_stand_v4": [1.6, 2.4, 9.0, Color("ff9a30")],
	"mtn_stone_cairn_shrine_v4": [1.0, 1.4, 6.0, Color("ffb040")],
	"kit_ivy_lantern_trellis_v4": [2.6, 1.8, 7.5, Color("ffb858")],
	"goblin_stew_cauldron_v4": [0.9, 2.2, 9.0, Color("ff9a30")],
	"crypt_iron_candelabra_v4": [1.8, 1.6, 7.0, Color("ffb858")],
	"crypt_soul_lantern_post_v4": [2.6, 1.6, 8.0, Color("3fe0d8")],
	"hacker_ward_pylon_v4": [2.8, 1.4, 7.0, Color("68ffae")],
	"vfx_hacker_ascii_rift_v4": [1.6, 2.4, 11.0, Color("68ffae")],
}

## The 16 named places. `core` is kept clear of scatter, `min_spacing` is the least distance to
## any other POI, `gap` the least air between two props, `roads` the bearings roads leave by.
## `bed` is a file in audio/generated_wave2. `interior` lists what its indoor scene owns.
## `backdrop` is [asset, east, south, yaw]: masses too big for the spacing rules. `keep_out` is
## the ground they fill, as (x, z, radius).
const POIS: Array[Dictionary] = [
	{
		"id": "sanctuary_plaza", "biome": "sanctuary", "name": "Sanctuary Plaza", "tier": 1,
		"center": Vector2(60, 80), "height": 1, "radius": 34.0, "core": 22.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Hearth, well and stalls in one lantern ring: the place every road home ends",
		"roads": [33, 102, 156, 193, 244], "bed": "amb_hearth_crackle_cozy", "fireflies": 22,
		"props": [
			["sanctuary_compass_hearth_v3", 351, 5, 0], ["statue_three_wizards_v4", 330, 12, 0], ["statue_owl_fountain_v4", 141, 12, 0],
			["sanctuary_tailor_stall", 300, 14, 0], ["sanctuary_alchemy_cauldron", 230, 13, 0], ["sanctuary_spell_lectern", 46, 12, 0],
			["sanctuary_well_v4", 120, 14, 0], ["sanctuary_notice_board_v4", 20, 16, 0], ["sanctuary_potion_rack_v4", 237, 15.7, 0],
			["sanctuary_supply_wagon_v4", 310, 19, 60], ["kit_market_clutter_cluster_v4", 290, 18, 0], ["sanctuary_wood_bench_v4", 55, 8, 0],
			["sanctuary_wood_bench_v4", 215, 8, 0], ["camp_lantern_v2", 70, 10, 0], ["camp_lantern_v2", 203, 10, 0],
			["camp_lantern_v2", 320, 9, 0], ["bldg_shrine_gazebo_v4", 45, 24, 0], ["bldg_wayfarer_tent_v4", 253, 25, 0],
			["kit_ivy_lantern_trellis_v4", 130, 22, 0], ["kit_sanctuary_arch_gate_v4", 32, 21, 0], ["garden_raised_herb_bed_v4", 225, 20, 0],
			["veh_broomstick_rack_v4", 285, 24, 0], ["sanctuary_signpost_v4", 95, 18, 0], ["tree_hero_v2", 335, 27, 0],
			["tree_twilight_oak_v4", 60, 29, 0], ["tree_twilight_oak_v4", 163, 28, 0], ["kit_mossy_stone_wall_v4", 300, 30, 0],
			["kit_mossy_stone_wall_v4", 230, 30, 0], ["kit_gothic_fence_v4", 140, 30, 0],
		],
		"interior": ["tavern_round_table_v4", "tavern_stone_hearth_v4", "tavern_keg_bar_v4", "tavern_bunk_cot_v4", "tavern_rug_cushion_set_v4", "clutter_tea_service_v4", "clutter_bard_instruments_v4", "tower_outfit_wardrobe_v4"],
		"prize": "relic_potion_trio_v4",
	},
	{
		"id": "citadel_approach", "biome": "citadel", "name": "Mountainside Citadel Approach", "tier": 2,
		"center": Vector2(108, -106), "height": 26, "radius": 60.0, "core": 24.0, "gap": 0.6, "min_spacing": 150.0,
		"mood": "Braziers climb to a gate cut in the mountain; every window above is lit",
		"roads": [216, 256], "bed": "music_citadel_library", "fireflies": 10,
		"backdrop": [["citadel_v3_exterior_facade", 0, 0, -45], ["citadel_v3_mountain_massif", 0, 0, -45]],
		"keep_out": [Vector3(133, -131, 52.0)] as Array[Vector3],
		"props": [
			["citadel_brazier_stand_v4", 205, 16, 0], ["citadel_brazier_stand_v4", 245, 16, 0], ["statue_gargoyle_perch_v4", 200, 21, 0],
			["statue_gargoyle_perch_v4", 252, 21.8, 0], ["castle_banner_v2", 190, 26, 0], ["statue_lunar_sundial_v4", 225, 24, 0],
			["sanctuary_notice_board_v4", 209, 30, 0], ["kit_gothic_fence_v4", 195, 33, 0], ["kit_gothic_fence_v4", 258, 34.6, 0],
			["camp_lantern_v2", 220, 36, 0], ["camp_lantern_v2", 240, 30, 0], ["sanctuary_wood_bench_v4", 235, 35, 0],
			["mtn_stone_cairn_shrine_v4", 200, 42, 0], ["ruin_stone_obelisk_v4", 253, 44, 0], ["mtn_twisted_cypress_v4", 186, 40, 0],
			["mtn_twisted_cypress_v4", 258, 48, 0], ["tree_moor_pine_v4", 215, 48, 0], ["tree_moor_pine_v4", 228, 52, 0],
			["kit_mossy_stone_wall_v4", 240, 44, 0], ["sanctuary_supply_wagon_v4", 208, 37, 70], ["camp_lantern_v2", 87, 57, 0],
		],
		"interior": ["citadel_v3_interior_shell", "citadel_v3_cavern_vestibule", "castle_mountain_envelope_v2", "castle_rock_interior_v2", "castle_balcony_overhang_v2", "castle_cliff_turret_v2", "castle_bookshelf_v2", "castle_chandelier_v2", "castle_reliquary_chest_v2", "castle_scrying_orb_v2", "citadel_alchemy_desk_v4", "citadel_orrery_v4", "citadel_tapestry_frame_v4", "citadel_throne_chair_v4", "citadel_weapon_rack_v4", "clutter_book_stacks_v4", "clutter_map_table_v4", "tower_spiral_stair_mod_v4", "tower_stained_glass_arch_v4"],
		"prize": "relic_astral_grimoire_v4",
	},
	{
		"id": "whispering_roots", "biome": "root_hollow", "name": "Whispering Root-Hollow", "tier": 2,
		"center": Vector2(-130, -90), "height": 12, "radius": 32.0, "core": 18.0, "gap": 0.4, "min_spacing": 150.0,
		"mood": "Hero trees lean over a mushroom ring; something small is counting coins",
		"roads": [21, 74, 217, 253], "bed": "amb_cavern_drips", "fireflies": 26,
		"props": [
			["tree_hero_v2", 340, 13, 0], ["tree_hero_v2", 194, 14, 0], ["briar_gnarled_stump_v4", 42, 9, 0],
			["flora_glow_fungi_cluster_v4", 0, 7, 0], ["flora_glow_fungi_cluster_v4", 150, 8, 0], ["goblin_burrow_v2", 226, 18, 0],
			["goblin_burrow_door_v4", 330, 21, 0], ["camp_lantern_v2", 60, 8, 0], ["camp_lantern_v2", 244, 10, 0],
			["sanctuary_signpost_v4", 120, 8, 0], ["wild_campfire_ring_v4", 165, 14, 0], ["tree_twilight_oak_v4", 40, 19, 0],
			["tree_twilight_oak_v4", 140, 20, 0], ["tree_twilight_oak_v4", 228, 25, 0], ["flora_woodland_fern_shrub_v4", 11, 14, 0],
			["flora_woodland_fern_shrub_v4", 190, 20, 0], ["goblin_totem_pole_v4", 315, 26, 0],
		],
		"interior": ["clutter_crystal_scales_v4"],
		"prize": "wizard_hat_relic_v4",
	},
	{
		"id": "cove_harbor", "biome": "waystone_cove", "name": "Waystone Cove Harbor", "tier": 1,
		"center": Vector2(-150, 118), "height": 1, "radius": 36.0, "core": 18.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "A pocket harbour under the cliff where the way out hums in the water",
		"roads": [78, 229, 340], "bed": "amb_emerald_fen_night", "fireflies": 18,
		"props": [
			["ruin_arch_v2", 321, 13, 0], ["cove_fishing_shrine_v4", 20, 12, 0], ["fen_wooden_dock_v4", 118, 22, 180],
			["cove_wizard_rowboat_v4", 108, 31, 90], ["cove_floating_buoy_v4", 128, 31, 0], ["camp_lantern_v2", 60, 9, 0],
			["camp_lantern_v2", 250, 9, 0], ["sanctuary_wood_bench_v4", 35, 8, 0], ["kit_stepping_stones_boulders_v4", 190, 17, 0],
			["cove_sunken_ship_rib_v4", 270, 16, 0], ["tree_marsh_willow_v4", 300, 18, 0], ["tree_marsh_willow_v4", 30, 20, 0],
			["kit_market_clutter_cluster_v4", 45, 14, 0], ["flora_fen_reeds_lilies_v4", 165, 20, 0], ["mtn_stone_cairn_shrine_v4", 285, 12, 0],
			["kit_mossy_stone_wall_v4", 320, 22, 0], ["camp_lantern_v2", 136, 32, 0],
		],
		"interior": [],
		"prize": "",
	},
	{
		"id": "fen_glade", "biome": "emerald_fen", "name": "Emerald Fen Glade", "tier": 1,
		"center": Vector2(320, 120), "height": 1.5, "radius": 36.0, "core": 18.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Boardwalks, reeds and toad-light; somebody still waters the garden",
		"roads": [89, 141, 252, 341], "bed": "amb_emerald_fen_night", "fireflies": 34,
		"props": [
			["outpost_shack_v2", 50, 13, 0], ["garden_herb_drying_rack_v4", 20, 10, 0], ["garden_raised_herb_bed_v4", 70, 18, 0],
			["garden_wheelbarrow_kit_v4", 35, 18, 0], ["camp_lantern_v2", 74, 9, 0], ["camp_lantern_v2", 220, 9, 0],
			["fen_wooden_dock_v4", 241, 24, 180], ["flora_fen_reeds_lilies_v4", 235, 20, 0], ["flora_fen_reeds_lilies_v4", 215, 22, 0],
			["tree_marsh_willow_v4", 190, 14, 0], ["tree_marsh_willow_v4", 5, 16.2, 0], ["tree_marsh_willow_v4", 60, 26, 0],
			["sanctuary_signpost_v4", 165, 8, 0], ["cove_waterwheel_mill_v4", 300, 26, 0], ["garden_bee_skep_hive_v4", 19, 16, 0],
			["kit_ivy_lantern_trellis_v4", 200, 22, 0], ["sanctuary_wood_bench_v4", 110, 9, 0],
		],
		"interior": ["tower_alchemy_hearth_v4"],
		"prize": "wizard_staff_aetherite_v4",
	},
	{
		"id": "oracle_stones", "biome": "oracle_highlands", "name": "Starlit Moor Stone Circle", "tier": 2,
		"center": Vector2(-110, -400), "height": 52, "radius": 34.0, "core": 18.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Seven stones on open heather, one bench facing the whole basin",
		"roads": [55, 122, 214, 252, 292, 307], "bed": "amb_emerald_fen_night", "fireflies": 12,
		"props": [
			["ruin_stone_obelisk_v4", 10, 14, 0], ["ruin_stone_obelisk_v4", 75, 14, 0], ["ruin_stone_obelisk_v4", 175, 14, 0],
			["ruin_stone_obelisk_v4", 265, 14, 0], ["ruin_broken_pillar_v4", 282, 15, 0], ["ruin_arch_v2", 345, 18, 0],
			["statue_lunar_sundial_v4", 30, 7, 0], ["sanctuary_wood_bench_v4", 190, 8, 180], ["camp_lantern_v2", 202, 6.4, 0],
			["camp_lantern_v2", 90, 9, 0], ["mtn_moonflower_clump_v4", 44, 11, 0], ["mtn_moonflower_clump_v4", 277, 10, 0],
			["mtn_stone_cairn_shrine_v4", 160, 9, 0], ["tree_moor_pine_v4", 25, 24, 0], ["tree_moor_pine_v4", 244, 24, 0],
			["bldg_watchtower_ruin_v4", 345, 27, 0], ["camp_lantern_v2", 278, 30, 0],
		],
		"interior": [],
		"prize": "",
	},
	{
		"id": "goblin_fort", "biome": "briar_deep", "name": "Goblin Hollow Fort", "tier": 2,
		"center": Vector2(-390, -150), "height": 25, "radius": 44.0, "core": 22.0, "gap": 0.4, "min_spacing": 150.0,
		"mood": "A junk-wood fort round one warm cookpot, loud with stolen lanterns",
		"roads": [38, 113, 207, 249, 320], "bed": "music_goblin_chase", "fireflies": 20,
		"props": [
			["goblin_stew_cauldron_v4", 0, 3, 0], ["bldg_goblin_scrap_hut_v4", 332, 14, 0], ["bldg_goblin_scrap_hut_v4", 20, 16, 0],
			["bldg_goblin_scrap_hut_v4", 190, 16, 0], ["goblin_totem_pole_v4", 350, 9, 0], ["goblin_loot_cart_v4", 225, 9, 40],
			["goblin_burrow_door_v4", 300, 20, 0], ["goblin_burrow_v2", 170, 21, 0], ["camp_lantern_v2", 100, 7, 0],
			["camp_lantern_v2", 265, 8, 0], ["goblin_scrap_barricade_v4", 70, 25, 180], ["goblin_scrap_barricade_v4", 90, 26, 180],
			["goblin_scrap_barricade_v4", 290, 27, 180], ["goblin_scrap_barricade_v4", 155, 27, 180], ["goblin_scrap_barricade_v4", 0, 27, 180],
			["goblin_snare_trap_v4", 55, 31, 0], ["goblin_snare_trap_v4", 225, 30, 0], ["briar_gnarled_stump_v4", 140, 18, 0],
			["tree_hero_v2", 340, 31, 0], ["tree_hero_v2", 199, 33, 0], ["tree_twilight_oak_v4", 100, 35, 0],
			["tree_twilight_oak_v4", 270, 36, 0], ["bldg_watchtower_ruin_v4", 30, 33, 0],
		],
		"interior": [],
		"prize": "relic_fractured_crown_v4",
	},
	{
		"id": "moonfall_abbey", "biome": "sunken_ruins", "name": "Moonfall Abbey Ruins", "tier": 2,
		"center": Vector2(-140, 350), "height": 1, "radius": 40.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "The abbey sank and went on singing; its bell still finds the lamps",
		"roads": [76, 162, 210, 292, 326], "bed": "amb_cavern_drips", "fireflies": 16,
		"props": [
			["crypt_bell_archway_v4", 355, 12, 0], ["ruin_arch_v2", 60, 14, 0], ["ruin_arch_v2", 250, 15, 0],
			["ruin_broken_pillar_v4", 30, 16, 0], ["ruin_broken_pillar_v4", 197, 14, 0], ["ruin_broken_pillar_v4", 336, 18, 0],
			["statue_sunken_guardian_v4", 306, 14, 0], ["camp_lantern_v2", 20, 8, 0], ["camp_lantern_v2", 235, 9, 0],
			["crypt_iron_candelabra_v4", 345, 7, 0], ["crypt_headstone_cluster_v4", 40, 22, 0], ["crypt_headstone_cluster_v4", 110, 18, 0],
			["hacker_glitch_crystal_v4", 220, 22, 0], ["flora_glow_fungi_cluster_v4", 190, 20, 0], ["tree_marsh_willow_v4", 10, 26, 0],
			["tree_twilight_oak_v4", 284, 27, 0], ["kit_mossy_stone_wall_v4", 120, 25, 0], ["sanctuary_wood_bench_v4", 110, 8, 0],
			["camp_lantern_v2", 17, 36, 0],
		],
		"interior": [],
		"prize": "",
	},
	{
		"id": "windmill_green", "biome": "windmill_terrace", "name": "Windmill Terrace", "tier": 1,
		"center": Vector2(640, 40), "height": 46, "radius": 42.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Three mills and a cider bench above rolling barley dusk",
		"roads": [49, 188, 261], "bed": "amb_hearth_crackle_cozy", "fireflies": 20,
		"props": [
			["landmark_windmill_tower_v4", 0, 32, 0], ["bldg_herbalist_cottage_v4", 300, 17, 0], ["sanctuary_supply_wagon_v4", 320, 11, 50],
			["kit_market_clutter_cluster_v4", 340, 14, 0], ["sanctuary_well_v4", 140, 11, 0], ["camp_lantern_v2", 100, 8, 0],
			["camp_lantern_v2", 215, 9, 0], ["sanctuary_wood_bench_v4", 120, 16, 180], ["kit_mossy_stone_wall_v4", 110, 24, 0],
			["kit_mossy_stone_wall_v4", 230, 24, 0], ["garden_wheelbarrow_kit_v4", 240, 14, 0], ["garden_bee_skep_hive_v4", 225, 18, 0],
			["veh_wizard_caravan_v4", 150, 20, 80], ["veh_pack_mule_v4", 165, 13, 40], ["sanctuary_signpost_v4", 30, 8, 0],
			["tree_twilight_oak_v4", 90, 30, 0], ["tree_twilight_oak_v4", 245, 32, 0], ["tree_moor_pine_v4", 330, 33, 0],
		],
		"interior": ["tavern_moon_clock_v4"],
		"prize": "",
	},
	{
		"id": "crystal_cavern_mouth", "biome": "crystal_mines", "name": "Crystal Cavern Mouth", "tier": 3,
		"center": Vector2(-560, -510), "height": 62, "radius": 44.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Mine carts and caged wisps before a doorway of singing amethyst",
		"roads": [51, 119, 172, 215], "bed": "amb_cavern_drips", "fireflies": 8,
		"props": [
			["cavern_crystal_arch_v4", 345, 20, 0], ["cavern_mine_cart_v4", 330, 12, 30], ["cavern_mine_cart_v4", 20, 14, 80],
			["cavern_suspended_cage_v4", 350, 10, 0], ["cavern_suspended_cage_v4", 207, 10, 0], ["camp_lantern_v2", 66, 8, 0],
			["camp_lantern_v2", 250, 9, 0], ["cavern_stalagmite_spire_v4", 315, 20, 0], ["cavern_stalagmite_spire_v4", 15, 24, 0],
			["mtn_crystal_spire_crag_v4", 300, 24, 0], ["mtn_crystal_spire_crag_v4", 35, 28, 0], ["crystal_formation_v2", 230, 16, 0],
			["crystal_formation_v2", 41, 16, 0], ["veh_crystal_sled_v4", 206, 18, 60], ["outpost_shack_v2", 240, 22, 0],
			["wild_campfire_ring_v4", 228, 11, 0], ["landmark_crystal_geyser_v4", 265, 30, 0], ["tree_aether_crystal_v4", 330, 32, 0],
			["tree_aether_crystal_v4", 205, 32, 0], ["cavern_treasure_pile_v4", 352, 25, 0], ["camp_lantern_v2", 340, 37, 0],
			["camp_lantern_v2", 153, 40, 0],
		],
		"interior": ["tower_enchanting_anvil_v4"],
		"prize": "relic_voidglass_focus_stand_v4",
	},
	{
		"id": "lantern_harbor", "biome": "lantern_harbor", "name": "Lantern Harbor", "tier": 1,
		"center": Vector2(80, 630), "height": -8, "radius": 46.0, "core": 22.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Net-frames, cider and a hundred lamps doubled in black water",
		"roads": [67, 109, 293, 306, 341], "bed": "amb_hearth_crackle_cozy", "fireflies": 24,
		"props": [
			["cove_fishing_shrine_v4", 123, 13, 0], ["bldg_herbalist_cottage_v4", 20, 17, 0], ["bldg_wayfarer_tent_v4", 40, 28, 0],
			["fen_wooden_dock_v4", 240, 34, 180], ["cove_wizard_rowboat_v4", 232, 40, 90], ["cove_floating_buoy_v4", 250, 42, 0],
			["kit_market_clutter_cluster_v4", 327, 10, 0], ["kit_market_clutter_cluster_v4", 140, 18, 0], ["sanctuary_supply_wagon_v4", 316, 14, 60],
			["camp_lantern_v2", 45, 8, 0], ["camp_lantern_v2", 165, 8, 0], ["camp_lantern_v2", 215, 20, 0],
			["sanctuary_notice_board_v4", 359, 9, 0], ["sanctuary_wood_bench_v4", 180, 14, 180], ["cove_waterwheel_mill_v4", 287, 36, 0],
			["cove_lighthouse_beacon_v4", 160, 34, 0], ["tree_marsh_willow_v4", 5, 28, 0], ["tree_marsh_willow_v4", 135, 30, 0],
			["kit_mossy_stone_wall_v4", 170, 25, 180], ["veh_aether_skiff_v4", 200, 30, 0], ["sanctuary_signpost_v4", 95, 9, 0],
		],
		"interior": [],
		"prize": "",
	},
	{
		"id": "starlit_observatory", "biome": "observatory_ridge", "name": "Starlit Observatory", "tier": 2,
		"center": Vector2(110, -670), "height": 128, "radius": 40.0, "core": 18.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "A brass eye, a warm stove and nothing above but sky",
		"roads": [77, 242, 266], "bed": "music_citadel_library", "fireflies": 8,
		"props": [
			["mtn_observatory_telescope_v4", 25, 8, 180], ["bldg_shrine_gazebo_v4", 350, 14, 0], ["citadel_orrery_v4", 60, 10, 0],
			["citadel_brazier_stand_v4", 93, 8, 0], ["citadel_brazier_stand_v4", 320, 9, 0], ["sanctuary_wood_bench_v4", 135, 9, 180],
			["camp_lantern_v2", 170, 8, 0], ["camp_lantern_v2", 253, 10, 0], ["statue_lunar_sundial_v4", 290, 11, 0],
			["wild_campfire_ring_v4", 230, 14, 0], ["bldg_wayfarer_tent_v4", 225, 21, 0], ["mtn_stone_cairn_shrine_v4", 165, 14, 0],
			["mtn_moonflower_clump_v4", 110, 15, 0], ["mtn_moonflower_clump_v4", 310, 18, 0], ["mtn_twisted_cypress_v4", 330, 24, 0],
			["mtn_twisted_cypress_v4", 120, 24, 0], ["tree_moor_pine_v4", 237, 30, 0], ["mtn_crystal_spire_crag_v4", 20, 28, 0],
			["camp_lantern_v2", 71, 36, 0],
		],
		"interior": ["clutter_arcane_hourglass_v4", "tower_familiar_corner_v4"],
		"prize": "relic_sector_zero_astrolabe_v4",
	},
	{
		"id": "moonfall_crypts", "biome": "sunken_crypts", "name": "Moonfall Crypts", "tier": 3,
		"center": Vector2(-450, 560), "height": 6, "radius": 44.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Teal soul-lamps lead down; one amber candle shows someone came back",
		"roads": [79, 133, 300], "bed": "amb_cavern_drips", "fireflies": 10,
		"props": [
			["crypt_gothic_mausoleum_v4", 330, 17, 0], ["crypt_gothic_mausoleum_v4", 210, 18, 0], ["crypt_gothic_mausoleum_v4", 30, 20, 0],
			["crypt_sarcophagus_v4", 0, 9, 0], ["crypt_sarcophagus_v4", 190, 10, 0], ["crypt_headstone_cluster_v4", 310, 24, 0],
			["crypt_headstone_cluster_v4", 50, 15, 0], ["crypt_headstone_cluster_v4", 240, 17, 0], ["crypt_headstone_cluster_v4", 170, 20, 0],
			["crypt_soul_lantern_post_v4", 345, 11, 0], ["crypt_soul_lantern_post_v4", 225, 12, 0], ["crypt_soul_lantern_post_v4", 100, 14, 0],
			["crypt_iron_candelabra_v4", 15, 7, 0], ["camp_lantern_v2", 160, 9, 0], ["camp_lantern_v2", 60, 8, 0],
			["crypt_bell_archway_v4", 100, 24, 0], ["kit_gothic_fence_v4", 350, 28, 0], ["kit_gothic_fence_v4", 20, 28, 0],
			["kit_gothic_fence_v4", 200, 28, 0], ["tree_marsh_willow_v4", 285, 30, 0], ["tree_marsh_willow_v4", 65, 30, 0],
			["statue_sunken_guardian_v4", 250, 30, 0], ["camp_lantern_v2", 320, 38, 0], ["camp_lantern_v2", 173, 41, 0],
		],
		"interior": ["hacker_relic_crate_v4"],
		"prize": "relic_forbidden_scrolls_v4",
	},
	{
		"id": "herbalist_village", "biome": "herbalist_valley", "name": "Herbalist Village", "tier": 1,
		"center": Vector2(480, 470), "height": 17, "radius": 46.0, "core": 22.0, "gap": 0.6, "min_spacing": 150.0,
		"mood": "Crooked cottages, bee skeps and stew-smoke round a duck pond",
		"roads": [72, 242, 351], "bed": "amb_hearth_crackle_cozy", "fireflies": 28,
		"props": [
			["sanctuary_well_v4", 9, 7, 0], ["bldg_herbalist_cottage_v4", 310, 17, 0], ["bldg_herbalist_cottage_v4", 10, 20, 0],
			["bldg_herbalist_cottage_v4", 215, 25, 0], ["outpost_shack_v2", 120, 20, 0], ["sanctuary_alchemy_cauldron", 330, 9, 0],
			["garden_alembic_still_v4", 339, 12, 0], ["garden_glass_terrarium_v4", 190, 9, 0], ["garden_raised_herb_bed_v4", 200, 13.2, 0],
			["garden_raised_herb_bed_v4", 290, 14, 0], ["garden_herb_drying_rack_v4", 25, 12, 0], ["garden_wheelbarrow_kit_v4", 175, 14, 0],
			["garden_bee_skep_hive_v4", 320, 25, 0], ["garden_bee_skep_hive_v4", 335, 26, 0], ["camp_lantern_v2", 30, 8, 0],
			["camp_lantern_v2", 160, 8, 0], ["camp_lantern_v2", 280, 9, 0], ["sanctuary_potion_rack_v4", 220, 12, 0],
			["sanctuary_wood_bench_v4", 150, 12, 0], ["kit_ivy_lantern_trellis_v4", 40, 20, 0], ["kit_mossy_stone_wall_v4", 300, 31, 0],
			["kit_mossy_stone_wall_v4", 200, 30, 0], ["tree_twilight_oak_v4", 30, 32, 0], ["tree_twilight_oak_v4", 291, 29, 0],
			["tree_hero_v2", 191, 36, 0], ["camp_lantern_v2", 125, 41.2, 0],
		],
		"interior": ["clutter_tea_service_v4", "tower_alchemy_hearth_v4"],
		"prize": "",
	},
	{
		"id": "floppy_badlands", "biome": "floppy_badlands", "name": "Ancient Floppy Badlands", "tier": 3,
		"center": Vector2(-670, 130), "height": 36, "radius": 44.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Square-cornered slabs stand in rust dust; travellers still leave lamps",
		"roads": [33, 120, 199, 335], "bed": "amb_cavern_drips", "fireflies": 6,
		"props": [
			["hacker_floppy_monolith_v4", 349, 13, 0], ["hacker_floppy_monolith_v4", 290, 17, 20], ["hacker_floppy_monolith_v4", 206, 18.8, 345],
			["hacker_data_shrine_v4", 20, 12, 0], ["hacker_terminal_lectern_v4", 310, 9, 0], ["hacker_relic_crate_v4", 321, 7.2, 30],
			["hacker_relic_crate_v4", 45, 15, 0], ["hacker_ward_pylon_v4", 0, 20, 0], ["hacker_ward_pylon_v4", 270, 20, 0],
			["hacker_ward_pylon_v4", 225, 22, 0], ["landmark_floating_obelisk_v4", 325, 26, 0], ["camp_lantern_v2", 60, 8, 0],
			["camp_lantern_v2", 240, 8, 0], ["wild_campfire_ring_v4", 255, 12, 0], ["bldg_wayfarer_tent_v4", 270, 27, 0],
			["mtn_stone_cairn_shrine_v4", 150, 10, 0], ["ruin_broken_pillar_v4", 215, 28, 0], ["hacker_glitch_crystal_v4", 27, 24, 0],
			["tree_aether_crystal_v4", 300, 32, 0], ["veh_crystal_sled_v4", 140, 18, 60], ["camp_lantern_v2", 268, 40, 0],
		],
		"interior": [],
		"prize": "relic_floppy_cipher_v4",
	},
	{
		"id": "sector_zero_breach", "biome": "sector_zero_rift", "name": "Sector-Zero Breach", "tier": 3,
		"center": Vector2(560, -520), "height": 72, "radius": 46.0, "core": 20.0, "gap": 0.5, "min_spacing": 150.0,
		"mood": "Green seams in black glass, and one camp fire that refuses to go out",
		"roads": [221, 323], "bed": "music_hacker_sector_zero", "fireflies": 4,
		"props": [
			["vfx_hacker_ascii_rift_v4", 60, 26, 0], ["hacker_ward_pylon_v4", 45, 17, 0], ["hacker_ward_pylon_v4", 85, 17, 0],
			["hacker_ward_pylon_v4", 110, 22, 0], ["hacker_data_shrine_v4", 65, 18, 0], ["hacker_terminal_lectern_v4", 90, 11, 0],
			["hacker_floppy_monolith_v4", 30, 24, 0], ["hacker_floppy_monolith_v4", 120, 28, 0], ["hacker_glitch_crystal_v4", 50, 31, 0],
			["hacker_glitch_crystal_v4", 100, 30, 0], ["hacker_glitch_crystal_v4", 140, 20, 0], ["hacker_relic_crate_v4", 130, 12, 0],
			["wild_campfire_ring_v4", 255, 10, 0], ["bldg_wayfarer_tent_v4", 270, 17, 0], ["camp_lantern_v2", 290, 8, 0],
			["camp_lantern_v2", 170, 9, 0], ["sanctuary_wood_bench_v4", 240, 14, 0], ["mtn_stone_cairn_shrine_v4", 165, 14, 0],
			["tree_aether_crystal_v4", 5, 30, 0], ["tree_aether_crystal_v4", 280, 32, 0], ["ruin_broken_pillar_v4", 150, 30, 0],
			["camp_lantern_v2", 36, 38, 0], ["camp_lantern_v2", 211, 42, 0],
		],
		"interior": [],
		"prize": "relic_floppy_cipher_v4",
	},
]

## Who lives where: [asset, role, most alive, nearest and farthest from the hub].
## Friends and neutrals never start a fight. A boss is alone of its kind in the whole world.
const SPAWNS := {
	"sanctuary": [
		["npc_tailor_quartermaster_v4", "friend", 1, 12.0, 18.0],
		["npc_alchemist_elder_v4", "friend", 1, 10.0, 18.0],
		["comp_wizard_cat_v4", "fauna", 1, 6.0, 24.0],
		["wizard_herbalist_v4", "friend", 1, 8.0, 20.0],
		["wizard_astromancer_v4", "friend", 1, 8.0, 20.0],
	],
	"citadel": [
		["oracle_warden_v2", "neutral", 4, 12.0, 46.0],
		["oracle_scholar_v2", "neutral", 2, 12.0, 36.0],
		["enemy_library_sentinel_v4", "hostile", 2, 40.0, 90.0],
		["enemy_oracle_inquisitor_v4", "hostile", 1, 50.0, 110.0],
		["enemy_grimoire_mimic_v4", "hostile", 2, 40.0, 100.0],
		["boss_astral_archon_v4", "boss", 1, 60.0, 120.0],
	],
	"root_hollow": [
		["goblin_scavenger_v2", "hostile", 3, 18.0, 75.0],
		["goblin_thief_v2", "hostile", 1, 20.0, 80.0],
		["comp_sporeling_sprite_v4", "fauna", 3, 10.0, 60.0],
		["fauna_moon_owl_v4", "fauna", 1, 14.0, 60.0],
	],
	"waystone_cove": [
		["goblin_scavenger_v2", "hostile", 2, 30.0, 70.0],
		["enemy_fen_stalker_v4", "hostile", 1, 36.0, 72.0],
		["fauna_fen_glow_toad_v4", "fauna", 2, 14.0, 50.0],
	],
	"emerald_fen": [
		["monster_fen_slime_king_v4", "hostile", 1, 50.0, 110.0],
		["enemy_fen_stalker_v4", "hostile", 2, 45.0, 110.0],
		["fauna_fen_glow_toad_v4", "fauna", 4, 14.0, 80.0],
		["fauna_lunar_moth_v4", "fauna", 2, 12.0, 60.0],
	],
	"oracle_highlands": [
		["skeleton_sentinel_v4", "hostile", 3, 30.0, 105.0],
		["enemy_syntax_gargoyle_v4", "hostile", 1, 40.0, 110.0],
		["oracle_warden_v2", "neutral", 1, 12.0, 40.0],
		["fauna_lantern_stag_v4", "fauna", 1, 30.0, 100.0],
	],
	"briar_deep": [
		["goblin_aggressive_v2", "hostile", 3, 14.0, 120.0],
		["goblin_tinkerer_v4", "hostile", 1, 12.0, 60.0],
		["enemy_goblin_shaman_v4", "hostile", 1, 14.0, 70.0],
		["enemy_goblin_bomber_v4", "hostile", 1, 20.0, 100.0],
		["enemy_goblin_trapper_v4", "hostile", 1, 30.0, 125.0],
		["enemy_goblin_rat_rider_v4", "hostile", 1, 40.0, 130.0],
		["enemy_goblin_brute_v4", "hostile", 1, 14.0, 60.0],
		["enemy_goblin_king_v4", "boss", 1, 8.0, 30.0],
		["boss_goblin_scrap_walker_v4", "boss", 1, 60.0, 130.0],
		["enemy_briar_treant_v4", "hostile", 1, 70.0, 132.0],
	],
	"sunken_ruins": [
		["skeleton_sentinel_v4", "hostile", 3, 24.0, 100.0],
		["enemy_bit_crawler_v4", "hostile", 2, 40.0, 105.0],
		["monster_moss_golem_v4", "hostile", 1, 50.0, 105.0],
		["boss_fen_bog_titan_v4", "boss", 1, 60.0, 108.0],
		["wisp_lantern_familiar_v4", "fauna", 2, 12.0, 60.0],
	],
	"windmill_terrace": [
		["goblin_scavenger_v2", "hostile", 2, 45.0, 115.0],
		["goblin_thief_v2", "hostile", 1, 45.0, 115.0],
		["fauna_moon_owl_v4", "fauna", 1, 20.0, 80.0],
	],
	"crystal_mines": [
		["enemy_crystal_basilisk_v4", "hostile", 2, 40.0, 120.0],
		["monster_mimic_chest_v4", "hostile", 1, 16.0, 40.0],
		["enemy_checksum_mimic_v4", "hostile", 1, 30.0, 90.0],
		["enemy_hex_hound_v4", "hostile", 3, 50.0, 122.0],
		["boss_amethyst_wyrm_v4", "boss", 1, 60.0, 120.0],
	],
	"lantern_harbor": [
		["goblin_thief_v2", "hostile", 2, 50.0, 105.0],
		["enemy_fen_stalker_v4", "hostile", 1, 60.0, 108.0],
		["fauna_moon_owl_v4", "fauna", 1, 20.0, 80.0],
	],
	"observatory_ridge": [
		["skeleton_sentinel_v4", "hostile", 2, 30.0, 100.0],
		["enemy_oracle_inquisitor_v4", "hostile", 1, 40.0, 105.0],
		["enemy_syntax_gargoyle_v4", "hostile", 2, 36.0, 108.0],
		["fauna_lunar_moth_v4", "fauna", 2, 12.0, 50.0],
	],
	"sunken_crypts": [
		["enemy_moonfall_lich_v4", "boss", 1, 20.0, 60.0],
		["skeleton_sentinel_v4", "hostile", 5, 20.0, 110.0],
		["enemy_cipher_shade_v4", "hostile", 2, 40.0, 112.0],
		["monster_glitch_wraith_v4", "hostile", 1, 50.0, 112.0],
		["wisp_lantern_familiar_v4", "fauna", 2, 14.0, 60.0],
	],
	"herbalist_valley": [
		["goblin_scavenger_v2", "hostile", 2, 60.0, 125.0],
		["goblin_thief_v2", "hostile", 1, 55.0, 125.0],
		["npc_alchemist_elder_v4", "friend", 1, 8.0, 24.0],
		["fauna_crystal_fox_v4", "fauna", 2, 30.0, 110.0],
	],
	"floppy_badlands": [
		["enemy_bit_crawler_v4", "hostile", 4, 30.0, 120.0],
		["enemy_hex_hound_v4", "hostile", 2, 45.0, 122.0],
		["enemy_checksum_mimic_v4", "hostile", 1, 20.0, 70.0],
		["enemy_sector_warden_v4", "hostile", 1, 40.0, 115.0],
		["goblin_tinkerer_v4", "hostile", 1, 24.0, 80.0],
	],
	"sector_zero_rift": [
		["hacker_phantom_v4", "hostile", 2, 30.0, 130.0],
		["monster_glitch_wraith_v4", "hostile", 2, 36.0, 135.0],
		["enemy_cipher_shade_v4", "hostile", 1, 40.0, 135.0],
		["enemy_sector_warden_v4", "hostile", 2, 24.0, 90.0],
		["enemy_voidglass_knight_v4", "hostile", 1, 40.0, 120.0],
		["enemy_syntax_gargoyle_v4", "hostile", 1, 50.0, 135.0],
		["boss_hacker_avatar_v4", "boss", 1, 30.0, 80.0],
	],
}

## What grows, per biome and layer:
## [lattice metres, share kept, least gap, {asset: weight}, least size, most size].
## `forage` is what the player can pick. Keep it out of pure decoration, so a mushroom one can
## see is a mushroom one can have.
const SCATTER := {
	"sanctuary": {
		"canopy": [9.12, 0.5, 5.1, {"tree_twilight_oak_v4": 3, "tree_hero_v2": 1}, 0.85, 1.25],
		"rocks": [26, 0.4, 8, {"kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.96, 0.6, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [10.56, 0.6, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 2, "forage_berry_bush_v2": 1}, 0.9, 1.1],
	},
	"citadel": {
		"canopy": [9.12, 0.55, 4.67, {"tree_moor_pine_v4": 3, "mtn_twisted_cypress_v4": 1}, 0.85, 1.25],
		"rocks": [18, 0.6, 6, {"kit_stepping_stones_boulders_v4": 2, "mtn_crystal_spire_crag_v4": 1}, 0.7, 1.15],
		"undergrowth": [5.27, 0.55, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [11.44, 0.5, 3.2, {"mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 1}, 0.9, 1.1],
	},
	"root_hollow": {
		"canopy": [7.22, 0.75, 4.25, {"tree_twilight_oak_v4": 3, "tree_hero_v2": 1}, 0.85, 1.25],
		"rocks": [22, 0.6, 8, {"briar_gnarled_stump_v4": 2, "kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.34, 0.8, 1.95, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [8.36, 0.7, 2.8, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_mushroom_v2": 3, "forage_berry_bush_v2": 1}, 0.9, 1.1],
	},
	"waystone_cove": {
		"canopy": [8.36, 0.6, 4.67, {"tree_marsh_willow_v4": 3, "tree_twilight_oak_v4": 1}, 0.85, 1.25],
		"rocks": [20, 0.6, 8, {"kit_stepping_stones_boulders_v4": 3, "crystal_formation_v2": 1}, 0.7, 1.15],
		"undergrowth": [4.96, 0.7, 2.25, {"flora_woodland_fern_shrub_v4": 1, "flora_fen_reeds_lilies_v4": 2}, 0.65, 1.1],
		"flowers": [10.56, 0.6, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 1, "forage_mushroom_v2": 1}, 0.9, 1.1],
	},
	"emerald_fen": {
		"canopy": [8.36, 0.6, 4.67, {"tree_marsh_willow_v4": 4, "tree_twilight_oak_v4": 1}, 0.85, 1.25],
		"rocks": [24, 0.5, 8, {"kit_stepping_stones_boulders_v4": 1, "briar_gnarled_stump_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.34, 0.8, 2.1, {"flora_fen_reeds_lilies_v4": 3, "flora_woodland_fern_shrub_v4": 2}, 0.65, 1.1],
		"flowers": [8.8, 0.7, 2.8, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 3, "forage_mushroom_v2": 1}, 0.9, 1.1],
	},
	"oracle_highlands": {
		"canopy": [11.4, 0.45, 5.1, {"tree_moor_pine_v4": 1}, 0.85, 1.25],
		"rocks": [17, 0.6, 7, {"kit_stepping_stones_boulders_v4": 3, "ruin_stone_obelisk_v4": 1}, 0.7, 1.15],
		"undergrowth": [5.89, 0.55, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [7.92, 0.7, 2.4, {"mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 2}, 0.9, 1.1],
	},
	"briar_deep": {
		"canopy": [6.69, 0.8, 4.25, {"tree_twilight_oak_v4": 4, "tree_hero_v2": 1}, 0.85, 1.25],
		"rocks": [20, 0.7, 8, {"briar_gnarled_stump_v4": 3, "kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.22, 0.85, 1.95, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [9.68, 0.6, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_berry_bush_v2": 3, "forage_mushroom_v2": 1}, 0.9, 1.1],
	},
	"sunken_ruins": {
		"canopy": [9.5, 0.55, 5.1, {"tree_marsh_willow_v4": 2, "tree_twilight_oak_v4": 2}, 0.85, 1.25],
		"rocks": [17, 0.65, 7, {"ruin_broken_pillar_v4": 3, "kit_stepping_stones_boulders_v4": 1, "crypt_headstone_cluster_v4": 1}, 0.7, 1.15],
		"undergrowth": [5.27, 0.65, 2.25, {"flora_woodland_fern_shrub_v4": 2, "flora_fen_reeds_lilies_v4": 1}, 0.65, 1.1],
		"flowers": [10.56, 0.6, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_mushroom_v2": 1, "forage_herb_flower_v2": 1}, 0.9, 1.1],
	},
	"windmill_terrace": {
		"canopy": [12.92, 0.45, 5.95, {"tree_twilight_oak_v4": 2, "tree_moor_pine_v4": 1}, 0.85, 1.25],
		"rocks": [22, 0.5, 8, {"kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.96, 0.65, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [8.8, 0.65, 2.8, {"mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 2, "forage_berry_bush_v2": 2}, 0.9, 1.1],
	},
	"crystal_mines": {
		"canopy": [9.88, 0.5, 5.1, {"tree_aether_crystal_v4": 2, "tree_moor_pine_v4": 2}, 0.85, 1.25],
		"rocks": [14, 0.75, 6, {"mtn_crystal_spire_crag_v4": 3, "crystal_formation_v2": 4, "cavern_stalagmite_spire_v4": 1}, 0.7, 1.15],
		"undergrowth": [6.2, 0.5, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [10.56, 0.6, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_mushroom_v2": 1}, 0.9, 1.1],
	},
	"lantern_harbor": {
		"canopy": [9.88, 0.5, 5.1, {"tree_marsh_willow_v4": 2, "tree_twilight_oak_v4": 1}, 0.85, 1.25],
		"rocks": [20, 0.6, 8, {"kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.96, 0.65, 2.25, {"flora_fen_reeds_lilies_v4": 2, "flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [11.44, 0.5, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 1, "forage_berry_bush_v2": 1}, 0.9, 1.1],
	},
	"observatory_ridge": {
		"canopy": [10.64, 0.45, 5.1, {"tree_moor_pine_v4": 3, "mtn_twisted_cypress_v4": 2}, 0.85, 1.25],
		"rocks": [16, 0.65, 6.5, {"mtn_crystal_spire_crag_v4": 1, "kit_stepping_stones_boulders_v4": 2}, 0.7, 1.15],
		"undergrowth": [6.82, 0.45, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [7.92, 0.7, 2.4, {"mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 1}, 0.9, 1.1],
	},
	"sunken_crypts": {
		"canopy": [8.74, 0.6, 5.1, {"tree_marsh_willow_v4": 3, "tree_twilight_oak_v4": 1}, 0.85, 1.25],
		"rocks": [15, 0.7, 6, {"crypt_headstone_cluster_v4": 4, "ruin_broken_pillar_v4": 1, "briar_gnarled_stump_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.96, 0.65, 2.25, {"flora_woodland_fern_shrub_v4": 2, "flora_fen_reeds_lilies_v4": 1}, 0.65, 1.1],
		"flowers": [9.68, 0.65, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_mushroom_v2": 2}, 0.9, 1.1],
	},
	"herbalist_valley": {
		"canopy": [9.12, 0.55, 5.1, {"tree_twilight_oak_v4": 4, "tree_hero_v2": 1}, 0.85, 1.25],
		"rocks": [24, 0.45, 8, {"kit_stepping_stones_boulders_v4": 1}, 0.7, 1.15],
		"undergrowth": [4.65, 0.75, 2.1, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [8.36, 0.7, 2.8, {"flora_glow_fungi_cluster_v4": 1, "mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 3, "forage_berry_bush_v2": 2, "forage_mushroom_v2": 1}, 0.9, 1.1],
	},
	"floppy_badlands": {
		"canopy": [14.44, 0.4, 5.95, {"tree_aether_crystal_v4": 1, "tree_moor_pine_v4": 1}, 0.85, 1.25],
		"rocks": [15, 0.65, 6.5, {"kit_stepping_stones_boulders_v4": 3, "ruin_broken_pillar_v4": 2, "hacker_glitch_crystal_v4": 1}, 0.7, 1.15],
		"undergrowth": [7.44, 0.4, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [14.08, 0.4, 3.2, {"mtn_moonflower_clump_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_herb_flower_v2": 1}, 0.9, 1.1],
	},
	"sector_zero_rift": {
		"canopy": [11.4, 0.5, 5.52, {"tree_aether_crystal_v4": 3, "tree_moor_pine_v4": 1}, 0.85, 1.25],
		"rocks": [14, 0.7, 6, {"hacker_glitch_crystal_v4": 3, "mtn_crystal_spire_crag_v4": 2, "ruin_stone_obelisk_v4": 1}, 0.7, 1.15],
		"undergrowth": [7.44, 0.4, 2.25, {"flora_woodland_fern_shrub_v4": 1}, 0.65, 1.1],
		"flowers": [13.2, 0.45, 3.2, {"flora_glow_fungi_cluster_v4": 1}, 0.6, 1.0],
		"forage": [32, 0.6, 9, {"forage_mushroom_v2": 1}, 0.9, 1.1],
	},
}

## The small lit places along the way, and which of them suit each biome.
const POCKETS := {
	"lantern_bench": [["camp_lantern_v2", 0, 0, 0], ["sanctuary_wood_bench_v4", 90, 2.2, 0], ["flora_woodland_fern_shrub_v4", 200, 3.4, 0]],
	"signpost_nook": [["camp_lantern_v2", 0, 0, 0], ["sanctuary_signpost_v4", 300, 2.2, 0], ["kit_mossy_stone_wall_v4", 20, 4.2, 0]],
	"wayside_shrine": [["mtn_stone_cairn_shrine_v4", 0, 0, 0], ["camp_lantern_v2", 80, 2.4, 0], ["mtn_moonflower_clump_v4", 250, 2.8, 0]],
	"camp_ring": [["wild_campfire_ring_v4", 0, 0, 0], ["sanctuary_wood_bench_v4", 150, 3.2, 0], ["kit_market_clutter_cluster_v4", 280, 3.8, 0]],
	"ivy_gate": [["kit_ivy_lantern_trellis_v4", 0, 0, 0], ["flora_woodland_fern_shrub_v4", 100, 3.6, 0], ["flora_glow_fungi_cluster_v4", 250, 3.4, 0]],
	"fallen_guard": [["camp_lantern_v2", 0, 0, 0], ["ruin_broken_pillar_v4", 320, 3.6, 0], ["crypt_headstone_cluster_v4", 60, 3.4, 0]],
	"last_lamp": [["camp_lantern_v2", 0, 0, 0], ["hacker_relic_crate_v4", 120, 2.2, 0], ["hacker_glitch_crystal_v4", 260, 3.4, 0]],
	"goblin_toll": [["goblin_totem_pole_v4", 0, 0, 0], ["camp_lantern_v2", 100, 2.4, 0], ["goblin_loot_cart_v4", 240, 3.4, 0]],
}

const BIOME_POCKETS := {
	"sanctuary": {"lantern_bench": 3, "signpost_nook": 1, "ivy_gate": 2},
	"citadel": {"wayside_shrine": 2, "lantern_bench": 2, "signpost_nook": 1},
	"root_hollow": {"ivy_gate": 2, "goblin_toll": 1, "lantern_bench": 1},
	"waystone_cove": {"lantern_bench": 2, "signpost_nook": 1, "wayside_shrine": 1},
	"emerald_fen": {"ivy_gate": 2, "lantern_bench": 2, "camp_ring": 1},
	"oracle_highlands": {"wayside_shrine": 3, "lantern_bench": 1, "camp_ring": 1},
	"briar_deep": {"goblin_toll": 3, "camp_ring": 1, "lantern_bench": 1},
	"sunken_ruins": {"fallen_guard": 3, "wayside_shrine": 1, "lantern_bench": 1},
	"windmill_terrace": {"lantern_bench": 2, "signpost_nook": 2, "camp_ring": 1},
	"crystal_mines": {"camp_ring": 2, "wayside_shrine": 1, "last_lamp": 1},
	"lantern_harbor": {"lantern_bench": 3, "signpost_nook": 1, "ivy_gate": 1},
	"observatory_ridge": {"wayside_shrine": 3, "camp_ring": 1},
	"sunken_crypts": {"fallen_guard": 3, "wayside_shrine": 1},
	"herbalist_valley": {"ivy_gate": 2, "lantern_bench": 2, "signpost_nook": 1},
	"floppy_badlands": {"last_lamp": 2, "camp_ring": 1, "wayside_shrine": 1},
	"sector_zero_rift": {"last_lamp": 3, "camp_ring": 1},
}

const WAYSTONE_PAD: Array[Array] = [
	["waystone_gateway_v2", 0, 0, 0],
	["vfx_waystone_rune_ring_v4", 180, 3.4, 0],
	["camp_lantern_v2", 120, 5.6, 0],
	["camp_lantern_v2", 240, 5.6, 0],
	["sanctuary_signpost_v4", 150, 7.6, 0],
]

const LANDMARKS: Array[Dictionary] = [
	{"name": "Citadel Facade", "asset": "citadel_v3_exterior_facade", "at": Vector2(108, -106), "top": 61.5, "glow": Color("ffb434")},
	{"name": "Crown Watch", "asset": "bldg_watchtower_ruin_v4", "at": Vector2(272, -298), "top": 24, "glow": Color("ff8a2a")},
	{"name": "Windmill Ridge", "asset": "landmark_windmill_tower_v4", "at": Vector2(640, 8), "top": 24, "glow": Color("ffb434")},
	{"name": "Lunar Arch", "asset": "landmark_lunar_arch_v4", "at": Vector2(-400, 224), "top": 38, "glow": Color("ffe0a0")},
	{"name": "Sector-Zero Monolith", "asset": "landmark_floating_obelisk_v4", "at": Vector2(622, -612), "top": 90, "glow": Color("68ffae")},
	{"name": "Observatory Dome", "asset": "bldg_shrine_gazebo_v4", "at": Vector2(110, -694), "top": 28, "glow": Color("9fd8ff")},
	{"name": "Harbor Light", "asset": "cove_lighthouse_beacon_v4", "at": Vector2(160, 676), "top": 40, "glow": Color("ffd070")},
]

## Around each of the six waystones. The finished gateway swaps in where the first prop stands.
const WAYSTONE_UPGRADE := "landmark_waystone_tier2_v4"

## What carries a road over water or a drop.
const SPANS := {
	"brook": "moor_stone_bridge_v4", "bog": "fen_wooden_dock_v4",
	"chasm": "mtn_rope_bridge_span_v4", "cavern": "cavern_rune_bridge_v4",
}


# Assets

static func asset_path(key: String) -> String:
	return "%s%s/%s.glb" % [BASE, ASSETS[key][0], key]


static func on_disk(key: String) -> bool:
	var path := asset_path(key)
	return FileAccess.file_exists(path) or ResourceLoader.exists(path)


static func foot(key: String) -> float:
	return ASSETS[key][1]


# Places

static func poi(id: String) -> Dictionary:
	for place in POIS:
		if place.id == id or place.biome == id:
			return place
	return {}


## This registry's name for a biome of either map.
static func biome_key(id: String) -> String:
	return LAYOUT_BIOMES.get(id, id)


## Do roadside lamps burn from the start? In Farnight (tier 3) they stand cold until a wizard
## lights them, and then mark the way home. Lamps of the POIs themselves always burn.
static func starts_lit(biome: String) -> bool:
	return poi(biome_key(biome)).tier < 3


## The land whose edge is nearest. A stand-in until the terrain can say biome_at().
static func biome_near(at: Vector2) -> String:
	var best := ""
	var least := INF
	for place in POIS:
		var far: float = at.distance_to(place.center) - place.radius
		if far < least:
			least = far
			best = place.biome
	return best


## Turns [asset, bearing, metres, turn] rows into world places.
static func lay_out(props: Array, middle: Vector2, turned := 0.0) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for row: Array in props:
		var way := deg_to_rad(float(row[1]) + turned)
		out.append({
			"asset": row[0],
			"at": middle + Vector2(sin(way), -cos(way)) * float(row[2]),
			"yaw": wrapf(deg_to_rad(float(row[3])) - way, -PI, PI),
			"foot": foot(row[0]),
		})
	return out


## The lamps among placed props: position, height, energy, reach and colour of each.
static func lamps(placed: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for prop in placed:
		if LAMPS.has(prop.asset):
			var lamp: Array = LAMPS[prop.asset]
			out.append({"at": prop.at, "height": lamp[0], "energy": lamp[1], "reach": lamp[2], "color": lamp[3]})
	return out


static func is_amber(color: Color) -> bool:
	return color.r > 0.9 and color.b < 0.5


## How far off something this tall still covers `pixels` on a 1080-line screen at 62 degrees.
static func read_distance(height: float, pixels := 24.0) -> float:
	return height * 540.0 / tan(deg_to_rad(31.0)) / pixels


# Pockets

## The lit pockets inside `area`. Asking for neighbouring areas never repeats or loses one.
static func pocket_anchors(area: Rect2) -> PackedVector2Array:
	var out := PackedVector2Array()
	var row_step := POCKET_STEP * sqrt(3.0) / 2.0
	var reach := area.grow(POCKET_NUDGE)
	for j in range(floori(reach.position.y / row_step), ceili(reach.end.y / row_step) + 1):
		var shift := 0.5 if posmod(j, 2) == 1 else 0.0
		for i in range(floori(reach.position.x / POCKET_STEP - shift), ceili(reach.end.x / POCKET_STEP - shift) + 1):
			var way := _roll(i, j, 11) * TAU
			var at := Vector2((i + shift) * POCKET_STEP, j * row_step)
			at += Vector2(cos(way), sin(way)) * POCKET_NUDGE * _roll(i, j, 12)
			if _holds(area, at):
				out.append(at)
	return out


## The dressing of the pocket at `anchor`, turned its own way.
static func pocket_props(anchor: Vector2, biome: String) -> Array[Dictionary]:
	var i := roundi(anchor.x * 4.0)
	var j := roundi(anchor.y * 4.0)
	var kind: String = _pick(BIOME_POCKETS[biome_key(biome)], _roll(i, j, 13))
	return lay_out(POCKETS[kind], anchor, _roll(i, j, 14) * 360.0)


## A pocket steps aside for a POI's core, its props and its masses.
static func pocket_is_free(anchor: Vector2) -> bool:
	for place in POIS:
		if anchor.distance_to(place.center) < place.core + POCKET_SPREAD:
			return false
		for solid: Vector3 in place.get("keep_out", []):
			if anchor.distance_to(Vector2(solid.x, solid.y)) < solid.z:
				return false
		if anchor.distance_to(place.center) < place.radius + POCKET_SPREAD:
			for prop in lay_out(place.props, place.center):
				if anchor.distance_to(prop.at) < prop.foot + POCKET_SPREAD:
					return false
	return true


# Scatter

static func chunk_area(chunk: Vector2i) -> Rect2:
	return Rect2(Vector2(chunk) * CHUNK - Vector2(HALF, HALF), Vector2(CHUNK, CHUNK))


## All that grows in one chunk: layer -> asset -> PackedVector4Array of (x, z, yaw, size).
## One asset's array is one MultiMesh, once split into TIERS.cell squares.
static func scatter_chunk(biome: String, chunk: Vector2i) -> Dictionary:
	var area := chunk_area(chunk)
	var solids := _solids_near(area)
	var layers: Dictionary = SCATTER[biome_key(biome)]
	var out := {}
	for layer: String in layers:
		var rule: Array = layers[layer]
		var rows := {}
		for spot in _lattice(layer, rule, area.grow(6.0)):
			var at := Vector2(spot.x, spot.y)
			var half: float = foot(spot.asset) * float(spot.size)
			if not _is_clear(at, minf(half, 1.0) if layer == "canopy" else half, solids):
				continue
			# Only what may be in the way of later layers is remembered: trunks and stones.
			if layer == "canopy":
				solids.append(Vector3(at.x, at.y, 0.6))
			elif layer == "rocks":
				solids.append(Vector3(at.x, at.y, half))
			if not _holds(area, at):
				continue
			if not rows.has(spot.asset):
				rows[spot.asset] = PackedVector4Array()
			rows[spot.asset].append(Vector4(at.x, at.y, spot.yaw, spot.size))
		out[layer] = rows
	return out


## Every candidate of a layer in `area`, from one lattice laid over the whole world. A nudge of
## at most (cell - gap) / 2 keeps any two at least `gap` apart, across chunk seams too.
static func _lattice(layer: String, rule: Array, area: Rect2) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var cell: float = rule[0]
	var nudge: float = (cell - rule[2]) * 0.5
	var salt := 100 + 10 * (CHUNK_BUDGET.keys().find(layer) + 1)
	for j in range(floori(area.position.y / cell) - 1, ceili(area.end.y / cell) + 1):
		for i in range(floori(area.position.x / cell) - 1, ceili(area.end.x / cell) + 1):
			var at := Vector2((i + 0.5) * cell, (j + 0.5) * cell)
			at += Vector2(_roll(i, j, salt), _roll(i, j, salt + 1)) * 2.0 * nudge - Vector2(nudge, nudge)
			# Thickets and glades, some 40 m across.
			if _roll(i, j, salt + 2) >= rule[1] * (0.5 + _patch(at, salt)) or not _holds(area, at):
				continue
			out.append({"x": at.x, "y": at.y, "asset": _pick(rule[3], _roll(i, j, salt + 3)),
				"yaw": _roll(i, j, salt + 4) * TAU, "size": lerpf(rule[4], rule[5], _roll(i, j, salt + 5))})
	return out


## Circles nothing may grow in: (x, z, radius).
static func _solids_near(area: Rect2) -> Array[Vector3]:
	var out: Array[Vector3] = []
	for place in POIS:
		out.append_array(place.get("keep_out", []))
		if not area.grow(place.radius + 8.0).has_point(place.center):
			continue
		out.append(Vector3(place.center.x, place.center.y, place.core))
		for prop in lay_out(place.props, place.center):
			out.append(Vector3(prop.at.x, prop.at.y, prop.foot + 0.3))
	for anchor in pocket_anchors(area.grow(POCKET_CLEAR + 8.0)):
		if pocket_is_free(anchor):
			out.append(Vector3(anchor.x, anchor.y, POCKET_CLEAR))
	return out


static func _is_clear(at: Vector2, half: float, solids: Array[Vector3]) -> bool:
	for solid in solids:
		var reach := solid.z + half
		if Vector2(solid.x, solid.y).distance_squared_to(at) < reach * reach:
			return false
	return true


## Like Rect2.has_point(), so that a spot on a seam belongs to one side only.
static func _holds(area: Rect2, at: Vector2) -> bool:
	return at.x >= area.position.x and at.y >= area.position.y and at.x < area.end.x and at.y < area.end.y


static func _pick(weights: Dictionary, roll: float) -> String:
	var total := 0.0
	for key: String in weights:
		total += weights[key]
	var left := roll * total
	for key: String in weights:
		left -= weights[key]
		if left < 0.0:
			return key
	return weights.keys()[-1]


## Smooth noise from 0 to 1 with bumps 40 m apart.
static func _patch(at: Vector2, salt: int) -> float:
	var p := at / 40.0
	var i := floori(p.x)
	var j := floori(p.y)
	var u := smoothstep(0.0, 1.0, p.x - i)
	var v := smoothstep(0.0, 1.0, p.y - j)
	return lerpf(lerpf(_roll(i, j, salt + 6), _roll(i + 1, j, salt + 6), u),
		lerpf(_roll(i, j + 1, salt + 6), _roll(i + 1, j + 1, salt + 6), u), v)


## A number from 0 up to 1 for a lattice place. Own arithmetic, so no engine update moves a tree.
static func _roll(i: int, j: int, salt: int) -> float:
	var h := (i * 374761393 + j * 668265263 + (salt + SEED) * 974711) & 0xffffffff
	h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
	h = ((h ^ (h >> 16)) * 461845907) & 0xffffffff
	return float(h ^ (h >> 15)) / 4294967296.0
