extends Node3D
## Builds the cozy world from CozyLayout: one shared basin of ground, water and stonework,
## and eight regions of dressing, of which only the wizard's own and its neighbours are awake.
## The citadel in its mountain is CozyCastle's; nothing here stands inside its rock.
##
## Add it to the world's viewport at the origin and call build() once. Then call
## update_streaming() and step() every tick. Models, textures and shaders are the
## diorama's and the province's own, read where they lie; the materials here are copies,
## so a change of style never reaches the other scenes.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Builder := preload("res://diorama/scripts/island_builder.gd")
const Island := preload("res://diorama/scripts/island_layout.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Ambience := preload("res://province/scripts/province_ambience.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Foraging := preload("res://cozy_lab/scripts/cozy_foraging.gd")

const DIORAMA_DIR := "res://diorama/assets/models/"
const PROVINCE_DIR := "res://province/assets/models/"
const GATEWAY := "res://diorama/assets/lookdev_v2/waystone_gateway.glb"
const DIORAMA_MODELS: Array[String] = ["bridge", "pedestal_lantern", "tree_hero", "tree_small",
	"crystal_cluster", "crystal_cluster_alt"]

const REFINED_DIR := "res://cozy_lab/assets/models_v2/"
## What version B draws in place of a set piece, on the same footprint and under the same
## lamps. `in` names the regions, or all of them; `every` takes one in so many; `sink` is how
## deep it stands, for these models end at the ground. The cove keeps its swirling gateway,
## and the woods mix both trees. The arch would open onto a solid wall, so the wall stays
## and fills it.
const REFINED := {
	"waystone_gateway": {"model": "waystone_gateway_v2", "in": ["oracle_highlands"], "sink": 0.1},
	"outpost_shack": {"model": "outpost_shack_v2", "sink": 0.15},
	"camp_lantern": {"model": "camp_lantern_v2", "sink": 0.05},
	"ruin_wall": {"model": "ruin_arch_v2", "in": ["sanctuary", "sunken_ruins"], "sink": 0.1, "keeps": true},
	"tree_hero": {"model": "tree_hero_v2", "every": 2, "sink": 0.1},
}
## How the canopy of version B glows, like version A's.
const CANOPY_GLOW := 0.14

const TOON_SHADER := "res://diorama/shaders/toon_pixel_surface.gdshader"
const CRYSTAL_SHADER := "res://diorama/shaders/crystal_glow.gdshader"
const FALL_SHADER := "res://diorama/shaders/waterfall.gdshader"
const SURFACE_SHADER := "res://province/shaders/province_surface.gdshader"
const TERRAIN_SHADER := "res://province/shaders/province_terrain.gdshader"
const WATER_SHADER := "res://province/shaders/province_water.gdshader"
const COMMON := "res://province/shaders/province_common.gdshaderinc"

const STYLES: Array[String] = ["pixel", "hybrid", "stylized"]
const SOLID_LAYER := 1
const SEED := 1442

const AMBER := Color("ffb040")
const CYAN := Color("3fd0ff")
const PHOSPHOR := Color("68ffae")

## A new region must be this much nearer before it takes over.
const HOLD := 1.0

## The first ones cast shadows and only serve hero lamps.
const POOL_SIZE := 10
const SHADOW_LIGHTS := 2
const LIGHT_FADE := 0.35
const LIGHT_PICK_EVERY := 0.15
const LIGHT_JUMP := 6.0

const FIREFLIES := {"sanctuary": 16, "citadel": 10, "root_hollow": 22, "waystone_cove": 17,
	"emerald_fen": 28, "oracle_highlands": 14, "briar_deep": 26, "sunken_ruins": 22}
const MOTHS := 40
const PETALS := 45
const MIST_WATER := 20
const MIST_LAND := 20
## Where mist lies on dry ground.
const MIST_BEDS: Array[Vector2] = [Vector2(-10.0, 12.0), Vector2(28.0, 17.0), Vector2(-14.0, 32.0), Vector2(-33.0, -18.0)]
## Solids are found by squares this wide.
const BUCKET := 4.0

## What bodies, bolts and the camera meet, per model at size 1:
## x, z, half width, half depth (0 makes it round), low, high.
const FOOTPRINTS := {
	"waystone_gateway": [[-1.6, 0.0, 0.55, 0.5, -0.2, 4.5], [1.6, 0.0, 0.55, 0.5, -0.2, 4.5]],
	"outpost_shack": [[0.0, 0.1, 1.9, 1.7, -0.5, 4.8]],
	"ruin_wall": [[0.0, 0.0, 2.0, 0.55, -0.35, 2.7]],
	"timber_fence": [[0.0, 0.0, 1.6, 0.25, -0.25, 1.18]],
	"roadside_shrine": [[0.0, 0.0, 0.65, 0.65, -0.35, 2.65]],
	"loot_chest": [[0.0, 0.0, 0.52, 0.36, -0.05, 0.76]],
	"gnarled_root": [[0.0, 0.0, 1.2, 0.42, -0.1, 0.7]],
	"cliff_boulder": [[0.1, 0.1, 2.1, 1.6, -0.9, 2.8]],
	"crystal_cluster": [[0.0, 0.0, 0.45, 0.0, 0.0, 1.2]],
	"crystal_cluster_alt": [[0.0, 0.0, 0.45, 0.0, 0.0, 1.2]],
	"camp_brazier": [[0.0, 0.0, 0.40, 0.0, -0.1, 1.0]],
	"camp_lantern": [[0.0, 0.0, 0.16, 0.0, -0.1, 2.8]],
	"pedestal_lantern": [[0.0, 0.0, 0.56, 0.0, -0.1, 2.6]],
	"tree_hero": [[0.0, 0.0, 0.85, 0.0, -0.6, 3.0]],
	"tree_small": [[0.0, 0.0, 0.38, 0.0, -0.4, 1.9]],
	"tree_jungle_hero": [[0.0, 0.0, 1.1, 0.0, -1.0, 7.0]],
	"tree_jungle_med": [[0.0, 0.0, 0.6, 0.0, -0.9, 4.5]],
	"tree_bog_cypress": [[0.0, 0.0, 0.8, 0.0, -1.2, 5.0]],
	"crystal_node": [[0.0, 0.0, 0.65, 0.0, -0.2, 2.0]],
}

## Where a model's lamps sit at size 1: place, colour, energy, reach, and whether it is a
## hero lamp worth a shadow.
const LAMPS := {
	"pedestal_lantern": [[Vector3(0.42, 1.30, 0.42), AMBER, 3.4, 7.0, true]],
	"outpost_shack": [[Vector3(0.0, 1.8, 2.15), AMBER, 2.1, 9.5, true]],
	"roadside_shrine": [[Vector3(0.0, 1.8, 0.35), AMBER, 2.0, 8.0]],
	"camp_brazier": [[Vector3(0.0, 1.2, 0.0), AMBER, 2.3, 9.0, true]],
	"camp_lantern": [[Vector3(0.7, 1.9, 0.0), AMBER, 1.6, 7.5]],
	"boardwalk_span": [[Vector3(2.7, 1.5, 1.3), AMBER, 1.1, 6.0]],
	"waystone_gateway": [[Vector3(0.0, 1.8, 0.8), CYAN, 2.2, 10.0]],
	"crystal_cluster": [[Vector3(0.0, 0.9, 0.0), CYAN, 1.5, 3.4]],
	"crystal_cluster_alt": [[Vector3(0.0, 0.9, 0.0), CYAN, 1.5, 3.4]],
	"crystal_node": [[Vector3(0.0, 1.3, 0.0), CYAN, 1.3, 6.5]],
}
## The bridge's five lantern posts: metres along it, and which side.
const BRIDGE_POSTS: Array[Vector2] = [Vector2(-3.55, -1.0), Vector2(-1.25, -1.0), Vector2(1.25, -1.0),
	Vector2(-2.95, 1.0), Vector2(2.95, 1.0)]

## Set pieces: model, x, z, degrees from south toward east, size.
## The chests in the hollow and the cove stand where the goblins' nests expect them.
const DRESSING := {
	"sanctuary": [
		# The court itself stays clear. All this stands round its edge, and leaves four ways open:
		# to the bridge, the causeway, the fen and the ruins.
		["pedestal_lantern", 7.2, 6.5, 200.0, 1.0],
		["pedestal_lantern", 17.4, 6.7, 160.0, 1.0],
		["camp_lantern", 1.5, 14.4, 150.0, 0.9],
		["camp_lantern", 1.7, 19.4, 200.0, 0.9],
		["camp_lantern", 5.3, 25.0, 200.0, 0.9],
		["camp_lantern", 10.2, 27.0, 170.0, 0.9],
		["tree_hero", 3.2, 24.6, 40.0, 1.15],
		["tree_hero", 19.0, 25.8, 20.0, 1.1],
		["timber_fence", 12.3, 27.2, 0.0, 1.0],
		["crystal_cluster_alt", 4.4, 27.2, 200.0, 1.0],
		["crystal_cluster", 15.2, 26.8, 110.0, 1.2],
		["ruin_wall", 13.4, 30.8, 190.0, 0.9],
		# This one keeps the town's lights out of the cove.
		["tree_small", 5.6, 27.6, 160.0, 1.1],
	],
	"citadel": [
		["camp_brazier", 3.0, -11.8, 0.0, 1.0],
		# Up the approach, and either side of the gate.
		["camp_lantern", 13.88, -8.22, 135.0, 0.9],
		["camp_lantern", 8.22, -13.88, 315.0, 0.9],
		["camp_brazier", 17.84, -10.49, 60.0, 1.0],
		["camp_brazier", 10.48, -17.84, 0.0, 1.0],
		["roadside_shrine", 4.5, -12.2, 35.0, 1.0],
		["ruin_wall", 4.6, -5.4, 80.0, 0.75],
		["tree_small", 2.4, -15.2, 200.0, 1.15],
		["tree_small", 1.4, -13.2, 80.0, 0.95],
		["crystal_cluster_alt", 4.0, -13.8, 90.0, 1.0],
		["camp_lantern", 8.5, -4.05, 180.0, 0.9],
		["camp_lantern", 11.25, -5.1, 0.0, 0.9],
		["camp_lantern", 9.4, -2.1, 180.0, 0.9],
		# This one keeps the town's lights out of the hollow.
		["tree_small", 3.6, -1.2, 120.0, 1.2],
	],
	"root_hollow": [
		["tree_hero", -14.4, -12.4, 20.0, 1.35],
		["tree_hero", -15.3, -3.6, 150.0, 1.1],
		["tree_small", -5.0, -13.4, 60.0, 1.2],
		["tree_small", -12.0, -16.4, 10.0, 1.25],
		["tree_small", -4.9, -3.4, 210.0, 1.2],
		["tree_small", -13.4, -0.9, 100.0, 1.15],
		["tree_small", -7.7, -1.2, 300.0, 1.05],
		["loot_chest", -7.6, -6.1, -24.0, 1.0],
		["gnarled_root", -6.5, -7.1, -24.0, 1.25],
		["gnarled_root", -6.2, -5.1, 75.0, 1.15],
		["gnarled_root", -12.2, -12.9, 30.0, 1.3],
		["ruin_wall", -13.9, -9.9, 78.0, 1.0],
		["ruin_wall", -7.6, -13.4, -14.0, 0.9],
		# This one keeps the town's lights out.
		["ruin_wall", -4.05, -4.85, 236.0, 0.6],
		["timber_fence", -12.8, -3.1, 95.0, 1.0],
		["timber_fence", -8.7, -3.7, 80.0, 0.9],
		["camp_brazier", -12.3, -8.2, 0.0, 0.95],
		["camp_lantern", -5.2, -11.6, 190.0, 0.9],
		["camp_lantern", -8.6, -0.1, 180.0, 0.9],
		["crystal_cluster", -16.6, -8.8, 40.0, 1.3],
		["crystal_cluster_alt", -4.4, -6.6, 160.0, 1.0],
		# Out by the west gate, and north toward the moor.
		["camp_lantern", -17.8, -5.4, 180.0, 0.9],
		["ruin_wall", -17.4, -10.8, -40.0, 0.8],
		["gnarled_root", -18.2, -13.0, 60.0, 1.2],
		["gnarled_root", -8.6, -23.6, 15.0, 1.4],
		["ruin_wall", -8.4, -28.6, 10.0, 0.9],
	],
	"waystone_cove": [
		["waystone_gateway", -13.6, 14.2, 139.0, 0.95],
		["outpost_shack", -14.9, 6.5, 68.0, 1.0],
		["loot_chest", -7.1, 7.9, -24.0, 1.0],
		["camp_brazier", -11.9, 9.4, 0.0, 0.95],
		["tree_small", -6.0, 5.2, 40.0, 1.25],
		["tree_small", -16.9, 3.7, 190.0, 1.15],
		["tree_small", -17.2, 9.4, 320.0, 1.2],
		["tree_small", -9.8, 17.7, 90.0, 1.1],
		["timber_fence", -8.0, 4.3, 82.0, 0.9],
		["timber_fence", -12.3, 3.4, 78.0, 1.0],
		["timber_fence", -7.2, 12.5, -20.0, 0.9],
		["ruin_wall", -14.4, 17.3, 58.0, 0.8],
		["crystal_cluster", -16.4, 13.6, 0.0, 1.2],
		["crystal_cluster_alt", -5.0, 8.4, 70.0, 0.95],
		["camp_lantern", -4.4, 9.1, 0.0, 0.9],
		["camp_lantern", -9.6, 16.5, 20.0, 0.9],
		# Boulders and a lantern on the ways south, and the edge of the western wood.
		["cliff_boulder", -4.4, 19.4, 100.0, 0.45],
		["cliff_boulder", -10.3, 19.7, 20.0, 0.42],
		["camp_lantern", -27.4, 7.6, 0.0, 0.9],
		["timber_fence", -26.5, 11.5, 85.0, 1.0],
		["gnarled_root", -31.8, 9.4, 80.0, 1.3],
	],
	"emerald_fen": [
		# The herbalist's cottage and garden.
		["outpost_shack", 37.6, 20.2, 236.0, 1.0],
		["timber_fence", 32.6, 18.8, 70.0, 1.0],
		["timber_fence", 37.4, 23.6, 5.0, 1.0],
		["roadside_shrine", 27.0, 14.2, 90.0, 1.0],
		["camp_lantern", 28.9, 8.3, 0.0, 0.9],
		["camp_lantern", 32.9, 17.0, 200.0, 0.9],
		["camp_lantern", 26.8, 17.4, 0.0, 0.9],
		["camp_lantern", 28.0, 25.4, 40.0, 0.9],
		["gnarled_root", 26.4, 20.4, 60.0, 1.2],
		["gnarled_root", 32.4, 22.6, 140.0, 1.4],
		["gnarled_root", 21.2, 7.2, 0.0, 1.2],
		["tree_bog_cypress", 21.0, 23.4, 80.0, 0.95],
		["tree_bog_cypress", 23.2, 34.6, 10.0, 1.0],
		# The sanctuary's side of the brook.
		["camp_lantern", 22.6, 12.6, 180.0, 0.9],
		["camp_lantern", 19.9, 8.4, 180.0, 0.9],
		["tree_small", 22.6, 19.4, 130.0, 1.2],
		# The trail down from the citadel's east cavern.
		["camp_lantern", 71.4, -4.6, 180.0, 0.9],
		["camp_brazier", 66.2, -0.4, 0.0, 1.0],
		["ruin_wall", 62.2, 3.6, 37.0, 0.8],
		["camp_lantern", 63.6, 8.2, 0.0, 0.9],
		["tree_small", 54.6, 9.0, 60.0, 1.1],
		["camp_lantern", 51.6, 14.2, 180.0, 0.9],
		["cliff_boulder", 47.2, 10.6, 70.0, 0.5],
		["ruin_wall", 44.6, 12.2, 21.0, 0.8],
		["tree_small", 46.6, 17.6, 200.0, 1.2],
		["camp_lantern", 42.8, 17.4, 180.0, 0.9],
		# Where the river goes under the mountain.
		["cliff_boulder", 28.9, 6.0, 20.0, 0.45],
	],
	"oracle_highlands": [
		["waystone_gateway", -14.0, -58.0, 90.0, 0.95],
		["camp_brazier", -15.6, -61.0, 0.0, 1.0],
		["camp_brazier", -17.0, -58.4, 90.0, 1.0],
		# The standing stones.
		["ruin_wall", -16.51, -48.94, 26.0, 0.5],
		["ruin_wall", -18.76, -48.69, -13.0, 0.5],
		["ruin_wall", -20.94, -53.70, -120.0, 0.5],
		["ruin_wall", -19.38, -55.10, -156.0, 0.5],
		["ruin_wall", -17.29, -55.33, -192.0, 0.5],
		["ruin_wall", -15.47, -54.28, -228.0, 0.5],
		["crystal_node", -21.6, -50.2, 20.0, 1.0],
		["crystal_node", -22.4, -44.0, 200.0, 0.9],
		# Round the warp, and on toward the briars.
		["camp_brazier", -7.6, -52.2, 30.0, 1.0],
		["camp_lantern", -8.0, -48.2, 180.0, 0.9],
		["roadside_shrine", -9.2, -46.8, 194.0, 1.0],
		["tree_small", -6.6, -47.2, 40.0, 1.1],
		["crystal_node", -7.2, -57.6, 60.0, 1.1],
		["cliff_boulder", -24.2, -54.6, 110.0, 0.6],
		["cliff_boulder", -13.0, -41.6, 40.0, 0.4],
		["camp_lantern", -19.6, -37.2, 180.0, 0.9],
		# The trail down from the citadel's ridge postern.
		["camp_brazier", 11.6, -78.4, 0.0, 1.0],
		["camp_brazier", 9.6, -74.6, 60.0, 1.0],
		["ruin_wall", 8.0, -80.2, 11.0, 0.8],
		["tree_small", 3.8, -79.4, 140.0, 1.2],
		["camp_lantern", 4.4, -73.4, 0.0, 0.9],
		["camp_lantern", -5.6, -67.4, 0.0, 0.9],
		["tree_small", -5.8, -63.2, 250.0, 1.1],
		["camp_lantern", -10.9, -64.6, 180.0, 0.9],
	],
	"briar_deep": [
		# The goblins' camp, in what was somebody's house.
		["outpost_shack", -35.5, -5.4, 90.0, 1.0],
		["camp_brazier", -33.8, -9.0, 0.0, 1.0],
		["loot_chest", -34.3, -2.1, 120.0, 1.0],
		["timber_fence", -35.8, -11.2, 10.0, 1.0],
		["timber_fence", -36.4, -0.2, -8.0, 1.0],
		["timber_fence", -29.1, -6.6, 92.0, 1.0],
		["timber_fence", -28.9, -2.8, 80.0, 1.0],
		["ruin_wall", -38.4, -7.6, 88.0, 0.7],
		["ruin_wall", -24.3, -7.7, 20.0, 0.9],
		["ruin_wall", -23.4, -18.8, 100.0, 0.9],
		# The grotto under the roots.
		["crystal_node", -36.9, -23.2, 30.0, 0.8],
		["gnarled_root", -36.6, -25.7, 45.0, 1.2],
		["loot_chest", -34.6, -26.0, 20.0, 1.0],
		["tree_jungle_hero", -37.0, -14.4, 20.0, 1.0],
		["tree_jungle_hero", -34.0, -17.4, 130.0, 0.9],
		["tree_jungle_hero", -22.6, -21.9, 200.0, 0.9],
		["tree_jungle_hero", -37.4, 3.6, 70.0, 0.95],
		["tree_jungle_hero", -26.0, 0.2, 300.0, 0.9],
		["tree_jungle_hero", -33.0, -33.4, 160.0, 0.8],
		["gnarled_root", -27.5, -9.8, 40.0, 1.2],
		["gnarled_root", -25.0, -29.0, -30.0, 1.4],
		["camp_lantern", -25.2, -14.4, 0.0, 0.9],
		["camp_lantern", -30.0, -23.2, 0.0, 0.9],
		["camp_lantern", -20.4, -32.6, 90.0, 0.9],
	],
	"sunken_ruins": [
		# The abbey's nave, open to the north.
		["ruin_wall", -19.4, 31.8, 90.0, 0.75],
		["ruin_wall", -19.4, 35.3, 90.0, 0.75],
		["ruin_wall", -10.7, 33.2, 90.0, 0.75],
		["ruin_wall", -10.7, 36.6, 90.0, 0.75],
		["ruin_wall", -15.0, 37.3, 0.0, 0.9],
		["ruin_wall", -19.8, 28.4, -30.0, 0.7],
		["roadside_shrine", -15.0, 35.9, 180.0, 1.0],
		["roadside_shrine", -8.0, 32.6, 180.0, 1.0],
		["camp_brazier", -17.4, 31.0, 0.0, 1.0],
		["camp_brazier", -12.4, 31.4, 40.0, 1.0],
		["camp_brazier", 5.4, 31.5, 0.0, 1.0],
		["crystal_node", -17.7, 36.0, 50.0, 0.7],
		["camp_lantern", -5.4, 31.3, 180.0, 0.9],
		["camp_lantern", -12.3, 25.0, 0.0, 0.9],
		["camp_lantern", -15.0, 19.6, 180.0, 0.9],
		["camp_lantern", -23.4, 25.2, 0.0, 0.9],
		# These shut the hidden way off from the river.
		["cliff_boulder", -3.7, 25.3, 80.0, 0.42],
		["cliff_boulder", -8.5, 27.9, 30.0, 0.26],
		["tree_bog_cypress", -23.6, 32.8, 40.0, 1.0],
		["tree_bog_cypress", -7.4, 36.6, 120.0, 0.95],
		["tree_bog_cypress", -18.4, 21.6, 210.0, 0.95],
		["tree_bog_cypress", 4.6, 36.8, 300.0, 0.95],
		["tree_hero", 8.8, 36.2, 80.0, 1.2],
		["gnarled_root", -24.6, 28.6, 20.0, 1.3],
	],
}
## Two roots grown up and over the way to the grotto: x, z, degrees from south toward east, size.
const ROOT_ARCHES := {"briar_deep": [[-33.6, -22.6, 45.0, 1.5], [-30.9, -19.6, 41.0, 1.35]]}
## The middle of the sanctuary's court, and how far round it nothing grows.
const COURT := Vector2(12.2, 16.2)
const COURT_CLEAR := 10.8
## The lookout over the valley: a step up from the terrace, behind the outer parapet. `foot`
## is where its steps begin.
const LOOKOUT := {"west": 9.0, "east": 11.5, "south": -3.5, "north": -5.5, "foot": -7.0, "low": 2.0, "high": 2.9}
## Where one stands to take in the view.
const LOOKOUT_SPOT := Vector3(10.25, 2.9, -4.2)
## And where the fen's far hillock looks down on the lake.
const LAKE_SPOT := Vector3(36.0, 1.4, 27.0)

## What grows: how many of each. Undergrowth is tucked against what stands there, reeds
## line the banks, and trees keep to the lands outside the old pockets.
const GROWTH := {
	"sanctuary": {"tree_small": 5, "tree_jungle_med": 4, "fern_clump": 48, "shroom_cluster": 16, "bog_reeds": 12},
	"citadel": {"tree_small": 7, "fern_clump": 34, "shroom_cluster": 8},
	"root_hollow": {"tree_jungle_med": 8, "tree_small": 3, "fern_clump": 64, "shroom_cluster": 28},
	"waystone_cove": {"tree_jungle_med": 7, "tree_small": 3, "fern_clump": 48, "shroom_cluster": 20, "bog_reeds": 26},
	"emerald_fen": {"tree_jungle_med": 7, "fern_clump": 70, "shroom_cluster": 22, "bog_reeds": 46},
	"oracle_highlands": {"tree_small": 9, "cliff_boulder": 2, "fern_clump": 32, "shroom_cluster": 5},
	"briar_deep": {"tree_jungle_hero": 4, "tree_jungle_med": 20, "fern_clump": 84, "shroom_cluster": 34},
	"sunken_ruins": {"tree_bog_cypress": 7, "tree_jungle_med": 8, "tree_small": 3, "fern_clump": 60, "shroom_cluster": 20,
		"bog_reeds": 22},
}
## Least and most size of what grows, where it is not the common one.
const SIZES := {"tree_small": Vector2(0.95, 1.35), "tree_jungle_med": Vector2(0.75, 1.1), "tree_jungle_hero": Vector2(0.75, 0.95),
	"tree_bog_cypress": Vector2(0.75, 1.05), "cliff_boulder": Vector2(0.25, 0.45)}
const COMMON_SIZE := Vector2(0.75, 1.15)
## Half the width of a tree's crown, and its height.
const CROWNS := {"tree_small": Vector2(1.7, 3.7), "tree_jungle_med": Vector2(3.2, 8.5), "tree_jungle_hero": Vector2(5.4, 14.5),
	"tree_bog_cypress": Vector2(2.9, 10.4)}
## How far from a region's middle things grow, and where the old pockets end.
const GROWTH_REACH := 25.0
const OLD_POCKETS := 18.0
## No tree may stand in the two great views from the lookout: bearings from and to, in
## degrees from east toward south, and how the line of sight climbs for every metre.
const VIEWS: Array[Vector3] = [Vector3(34.0, 64.0, -0.05), Vector3(-146.0, -131.0, 0.17)]

## What CozyCrystals and CozyLoot draw for themselves once an expedition is on.
const INTERACTIVE: Array[String] = ["crystal_cluster", "crystal_cluster_alt", "loot_chest"]

const STONE := {
	"cobble": ["cobble", Color(1.06, 1.02, 1.04), 0.0, true],
	"riser": ["cliff_stone", Color(1.18, 1.12, 1.18), 0.0, true],
	"trim": ["cliff_stone", Color(1.36, 1.30, 1.32), 0.0, true],
	"kerb": ["castle_brick", Color(1.36, 1.30, 1.28), 0.0, true],
	"mossy": ["castle_brick", Color(0.92, 1.18, 1.02), 0.0, true],
}
## The compass let into the court: rings by radius and width, then points by bearing from
## north, inner and outer radius, and half their width.
const COMPASS_RINGS: Array[Vector2] = [Vector2(2.75, 0.08), Vector2(4.5, 0.10), Vector2(4.8, 0.04), Vector2(9.1, 0.16)]
const COMPASS_POINTS: Array[Vector4] = [
	Vector4(0.0, 2.9, 6.1, 0.34), Vector4(90.0, 2.9, 6.1, 0.34), Vector4(180.0, 2.9, 6.1, 0.34), Vector4(270.0, 2.9, 6.1, 0.34),
	Vector4(45.0, 2.9, 4.4, 0.22), Vector4(135.0, 2.9, 4.4, 0.22), Vector4(225.0, 2.9, 4.4, 0.22), Vector4(315.0, 2.9, 4.4, 0.22)]

var reveal := 0.0
var style_mode := "pixel"
var art_v2 := true                      ## version B of what REFINED lists, or version A
var load_all := false
var reveal_materials: Array[ShaderMaterial] = []
var region_roots := {}                  ## id -> Node3D
var light_pool: Array[OmniLight3D] = []
var chests := {}                        ## region id -> Vector3
var missing_models: Array[String] = []

var _built := false
var _clock := 0.0
var _rng := RandomNumberGenerator.new()
var _terrain_base: Node3D
var _water: Node3D
var _shared_body: StaticBody3D
var _bodies := {}                       ## region id -> StaticBody3D
var _current := ""
var _active: Array[String] = []

var _models := {}                       ## name -> Array of parts
var _named_paints := {}                 ## material name -> the one copy in use
var _own_paints := {}                   ## the province's material -> our copy
var _base_shaders := {}                 ## our material -> shader path
var _fall_paints: Array[ShaderMaterial] = []
var _plain_paints: Array[BaseMaterial3D] = []
var _variants := {}                     ## "style path" -> Shader

var _solids: Array[Solid] = []
var _buckets := {}                      ## Vector2i -> Array of Solid
var _interactive_statics: Array[GeometryInstance3D] = []
var _lamps: Array[Lamp] = []
var _slots: Array[Lamp] = []
var _levels := PackedFloat32Array()
var _wanted: Array[Lamp] = []
var _wanted_heroes: Array[Lamp] = []
var _pick_wait := 0.0
var _focus := Vector3(INF, 0.0, 0.0)
var _light_focus := Vector3(INF, 0.0, 0.0)

var _halos: Array[MeshInstance3D] = []
var _pulses := {}                       ## "halo", "circuit", "veil", with "_v2" for version B's -> [material, energy]
var _looks: Array[Look] = []
var _swarms := {}                       ## kind -> Swarm

var _placed := 0
var _triangles := 0
var trees: Array[Array] = []            ## model, spot and size of each one set down or grown
var _colliders := 0
var _worn := PackedFloat32Array()        ## road weight on the ground's own grid


## Something one cannot walk through. `hz` of 0 makes it round.
class Solid:
	var x: float
	var z: float
	var hx: float
	var hz: float
	var yaw: float
	var turn: Vector2
	var low: float
	var high: float

	func touches(px: float, pz: float, radius: float) -> bool:
		var dx := px - x
		var dz := pz - z
		if hz == 0.0:
			return dx * dx + dz * dz < (hx + radius) * (hx + radius)
		var out_x := maxf(absf(dx * turn.x - dz * turn.y) - hx, 0.0)
		var out_z := maxf(absf(dx * turn.y + dz * turn.x) - hz, 0.0)
		return out_x * out_x + out_z * out_z < maxf(radius * radius, 1e-9)


class Lamp:
	var at: Vector3
	var color: Color
	var energy: float
	var reach: float
	var is_hero := false
	var is_flame := true
	var home := ""                      ## region id; empty is always awake
	var phase := 0.0


## One kind of small life, drawn in a single call. `homes` names each one's region.
class Swarm:
	var node: MultiMeshInstance3D
	var buffer := PackedFloat32Array()
	var members: Array[Ambience.Mote] = []
	var homes: Array[String] = []


func _init() -> void:
	name = "CozyRegions"


## Makes the whole world. Does nothing the second time.
func build() -> void:
	if _built:
		return
	_built = true
	_rng.seed = SEED
	_sculpt()

	_terrain_base = _group("TerrainBase", self)
	_water = _group("CobaltWater", self)
	_shared_body = _body("SharedBody", _terrain_base)
	for region in Layout.REGIONS:
		var root := _group("Region_" + region.id, self)
		region_roots[region.id] = root
		_bodies[region.id] = _body("Body", root)

	_build_ground()
	_build_decks()
	_build_stonework()
	_build_water()
	for region in Layout.REGIONS:
		_dress(region.id)
	_make_light_pool()
	_build_ambience()
	set_style_mode(style_mode)

	var start: Vector3 = Layout.REGIONS[0].warp_pos
	update_streaming(start, 0.0)
	step(0.0)


# Streaming

## Call every tick with the wizard's place. Keeps their pocket and its neighbours awake.
func update_streaming(focus_pos: Vector3, _dt: float) -> void:
	_focus = focus_pos
	var at := Vector2(focus_pos.x, focus_pos.z)
	var nearest := Layout.get_region_at(at.x, at.y)
	if _current == "":
		_current = nearest.id
	var here := Layout.get_region(_current)
	if at.distance_to(nearest.center) < at.distance_to(here.center) - HOLD:
		_current = nearest.id
		here = nearest

	# Neighbours see each other, whichever of the two names the other.
	var wanted: Array[String] = []
	for region in Layout.REGIONS:
		if load_all or region.id == _current or here.neighbors.has(region.id) or region.neighbors.has(_current):
			wanted.append(region.id)
	if wanted != _active:
		_activate(wanted)


## True keeps all eight regions awake for the full vista.
func set_load_all(enabled: bool) -> void:
	load_all = enabled
	if _built:
		update_streaming(_focus, 0.0)


func _activate(ids: Array[String]) -> void:
	_active = ids
	for id: String in region_roots:
		var awake := ids.has(id)
		region_roots[id].visible = awake
		_bodies[id].collision_layer = SOLID_LAYER if awake else 0
	for swarm: Swarm in _swarms.values():
		for k in swarm.members.size():
			if not _is_awake(swarm.homes[k]):
				swarm.members[k].hide(swarm.buffer)
	_pick_wait = 0.0


func _is_awake(id: String) -> bool:
	return id == "" or _active.has(id)


func get_region_status() -> Dictionary:
	return {
		"current_id": _current,
		"current_name": Layout.get_region(_current).get("name", ""),
		"active_ids": _active.duplicate(),
		"active": _active.size(),
		"total": Layout.REGIONS.size(),
		"load_all": load_all,
	}


# Every tick

## Moves the water, lights and small life along.
func step(dt: float) -> void:
	if not _built:
		return
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)
	_update_lights(dt)
	_glow_waystone()
	for swarm: Swarm in _swarms.values():
		for k in swarm.members.size():
			if _is_awake(swarm.homes[k]):
				swarm.members[k].draw(_clock, swarm.buffer)
		swarm.node.multimesh.buffer = swarm.buffer


## 0 is magic, 1 the circuit underneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", reveal)
	if not _built:
		return
	_glow_waystone()
	var flies: Swarm = _swarms["fireflies"]
	for fly in flies.members:
		fly.paint(flies.buffer, fly.color.lerp(PHOSPHOR, Ambience.REVEAL_SHIFT * reveal))


## Version B draws the painted models of REFINED, version A the diorama's and the province's
## own. What blocks, what is lit and what grows are the same in both.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for look in _looks:
		_wear(look)
	if _built:
		# Paints made just now have missed these.
		set_style_mode(style_mode)
		set_reveal(reveal)


## Takes the still crystals and chests out of sight, for whoever puts live ones in their
## place. What they block and the light they give stay.
func hide_interactive_statics() -> void:
	for node in _interactive_statics:
		node.visible = false


# Questions

## True where a body of this radius cannot stand: off the walkable ground, or into
## something solid. The answer is the same whether or not the pocket is awake.
func is_blocked(x: float, z: float, radius := 0.32) -> bool:
	if not Layout.is_walkable(x, z):
		return true
	var ground := Layout.get_ground_height(x, z)
	for solid: Solid in _solids_near(x, z):
		if solid.high > ground + 0.3 and solid.low < ground + 1.8 and solid.touches(x, z, radius):
			return true
	return false


## True where a bolt or the camera's arm would be inside something.
func is_solid_bolt_obstacle(pos: Vector3) -> bool:
	if pos.y <= Layout.terrain_height(pos.x, pos.z):
		return true
	for deck in Layout.DECKS:
		var at := Layout.on_deck(deck, pos.x, pos.z)
		if at.x < 0.0 or at.x > 1.0 or absf(at.y) > deck.half:
			continue
		var over := pos.y - Layout.deck_profile(deck, at.x)
		var kerb := _kerb_height(deck) if absf(at.y) > deck.half - 0.22 else 0.0
		if over <= kerb and over > -0.6:
			return true
	for solid: Solid in _solids_near(pos.x, pos.z):
		if pos.y >= solid.low and pos.y <= solid.high and solid.touches(pos.x, pos.z, 0.0):
			return true
	return false


func get_stats() -> Dictionary:
	var lit := 0
	var shadows := 0
	for light in light_pool:
		lit += int(light.visible)
		shadows += int(light.shadow_enabled)
	var motes := {}
	for kind: String in _swarms:
		motes[kind] = _swarms[kind].members.size()
	return {
		"regions": Layout.REGIONS.size(),
		"active_regions": _active.size(),
		"models": _models.size(),
		"missing_models": missing_models.size(),
		"placed": _placed,
		"draw_nodes": find_children("*", "GeometryInstance3D", true, false).size(),
		"triangles": _triangles,
		"materials": reveal_materials.size() + _plain_paints.size(),
		"solids": _solids.size(),
		"colliders": _colliders,
		"lamps": _lamps.size(),
		"light_pool": light_pool.size(),
		"lights_on": lit,
		"shadow_lights": shadows,
		"motes": motes,
		"style": style_mode,
		"art_version": "B" if art_v2 else "A",
		"reveal": reveal,
	}


## Every lamp's place, for anything that wants to gather round one.
func lamp_positions() -> Array[Vector3]:
	var found: Array[Vector3] = []
	for lamp in _lamps:
		found.append(lamp.at)
	return found


## Where the gateways out of the world stand, the cove's first.
func get_waystone_positions() -> Array[Vector3]:
	var found: Array[Vector3] = []
	for region in Layout.REGIONS:
		for piece: Array in DRESSING[region.id]:
			if piece[0] == "waystone_gateway":
				found.append(Vector3(piece[1], Layout.get_ground_height(piece[1], piece[2]), piece[2]))
	return found


func _solids_near(x: float, z: float) -> Array:
	return _buckets.get(Vector2i(floori(x / BUCKET), floori(z / BUCKET)), [])


# Style

## "pixel" has hard texels and three flat tones, "hybrid" hard texels under soft light,
## "stylized" is smooth throughout.
func set_style_mode(mode: String) -> void:
	if not STYLES.has(mode):
		push_error("Unknown style %s" % mode)
		return
	style_mode = mode
	for m: ShaderMaterial in _base_shaders:
		m.shader = _variant(_base_shaders[m], mode)
	# The pixel falls are cut into columns, the others are painted strands.
	for m in _fall_paints:
		m.shader = load(FALL_SHADER if mode == "pixel" else WATER_SHADER)
	for m in _plain_paints:
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS if mode == "stylized" \
			else BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS


## A shader of the diorama's or the province's with its texture filter and light steps
## changed. Each is made once.
func _variant(path: String, mode: String) -> Shader:
	var key := "%s %s" % [mode, path]
	if _variants.has(key):
		return _variants[key]
	var code: String = (load(path) as Shader).code
	const SOFT := "smoothstep(-0.04, 0.10, facing)"
	const SOFT_FULL := "smoothstep(0.38, 0.62, facing)"
	match path:
		TOON_SHADER:
			if mode != "pixel":
				code = _swap(code, "0.45 * step(0.04, facing) + 0.55 * step(0.50, facing)",
					"0.45 * %s + 0.55 * %s" % [SOFT, SOFT_FULL])
				code = _swap(code, "rim = step(0.70, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));",
					"rim = smoothstep(0.60, 0.82, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));")
			if mode == "stylized":
				code = _swap(code, "filter_nearest", "filter_linear")
		CRYSTAL_SHADER:
			if mode == "stylized":
				code = _swap(code, "filter_nearest", "filter_linear")
		SURFACE_SHADER, TERRAIN_SHADER:
			var common := load(COMMON) as ShaderInclude
			code = _swap(code, "#include \"%s\"" % COMMON, common.code)
			if mode != "stylized":
				code = _swap(code, "filter_linear_mipmap", "filter_nearest_mipmap")
			if mode == "pixel":
				code = _swap(code, "0.42 * %s + 0.58 * %s" % [SOFT, SOFT_FULL],
					"0.42 * step(0.04, facing) + 0.58 * step(0.50, facing)")
			if path == TERRAIN_SHADER:
				# The province paints for hundreds of metres; a pocket wants smaller stones, and
				# has no gloomy west.
				code = _swap(code, "CLIFF_SPAN = 9.0", "CLIFF_SPAN = 5.0")
				code = _swap(code, "ROAD_SPAN = 5.0", "ROAD_SPAN = 3.2")
				code = _swap(code, "JUNGLE_SPAN = 7.0", "JUNGLE_SPAN = 4.5")
				code = _swap(code, "BOG_SPAN = 9.0", "BOG_SPAN = 5.0")
				code = _swap(code, "smoothstep(-2.0, 18.0, world_pos.y)", "smoothstep(-3.0, 7.0, world_pos.y)")
				code = _swap(code, "float west = (1.0 - smoothstep(-12.0, 0.0, ground.x)) * (1.0 - reveal);",
					"float west = 0.0;")
	var shader := Shader.new()
	shader.code = code
	_variants[key] = shader
	return shader


func _swap(code: String, from: String, to: String) -> String:
	if not code.contains(from):
		push_error("Shader no longer says: %s" % from)
	return code.replace(from, to)


## Takes a material into the reveal, the clock and the styles.
func _adopt(m: ShaderMaterial) -> void:
	if reveal_materials.has(m):
		return
	reveal_materials.append(m)
	var path := m.shader.resource_path
	if path in [TOON_SHADER, CRYSTAL_SHADER, SURFACE_SHADER, TERRAIN_SHADER]:
		_base_shaders[m] = path


# Models

class Part:
	var title: String
	var mesh: Mesh
	var xf: Transform3D
	var casts: bool
	var triangles: int


## The set pieces of one kind in one region that differ between the versions.
class Look:
	var home: Node3D
	var kind: String
	var places: Array[Transform3D] = []
	var plain: Array[Node3D] = []       ## version A
	var refined: Array[Node3D] = []     ## version B, empty until wanted, or if its model failed


## A model's meshes in our own materials. Each file is read once.
func _model(kind: String) -> Array:
	if _models.has(kind):
		return _models[kind]
	var parts: Array[Part] = []
	_models[kind] = parts
	var root: Node3D
	var unused: Array[ShaderMaterial] = []
	if kind == "waystone_gateway":
		root = Glb.load_scene(GATEWAY)
	elif kind.ends_with("_v2"):
		root = _read_refined(kind)
	elif kind in DIORAMA_MODELS:
		root = Glb.load_scene(DIORAMA_DIR + kind + ".glb")
		if root != null:
			Glb.apply_diorama_materials(root, unused)
	else:
		root = Mats.load_glb_with_materials(PROVINCE_DIR + kind + ".glb", unused)
	if root == null:
		missing_models.append(kind)
		return parts

	var nodes := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		nodes.append(root)
	for node: MeshInstance3D in nodes:
		var part := Part.new()
		part.title = node.name
		part.casts = node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF and not part.title.contains("Glow")
		var at: Node = node
		while at != root:
			part.xf = (at as Node3D).transform * part.xf
			at = at.get_parent()
		# The province shares its meshes between scenes.
		var mesh: Mesh = node.mesh.duplicate()
		for i in mesh.get_surface_count():
			var source := node.mesh.surface_get_material(i)
			mesh.surface_set_material(i, _own(kind, source, i))
		part.mesh = mesh
		part.triangles = _triangles_in(mesh)
		parts.append(part)
	root.free()
	return parts


## A model of version B. The gateway keeps the materials it came with, as version A's does,
## and so does all that glows. The rest gets the diorama's paint, and backs to its sheets.
func _read_refined(kind: String) -> Node3D:
	var root := Glb.load_scene(REFINED_DIR + kind + ".glb")
	if root == null or kind == "waystone_gateway_v2":
		return root
	for node: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		if node.name.contains("Glow"):
			continue
		var is_canopy := node.name.contains("Canopy")
		var paint := Pal.make_surface_mat("", Color.WHITE, Vector3.ONE, CANOPY_GLOW if is_canopy else 0.0,
			Glb.SWAY if is_canopy else 0.0)
		if paint is ShaderMaterial:
			paint.set_shader_parameter("albedo_tex", (node.mesh.surface_get_material(0) as BaseMaterial3D).albedo_texture)
		node.mesh = Foraging._two_sided(node.mesh, Vector2(0.0, 1.0))
		node.mesh.surface_set_material(0, paint)
	return root


func _own(kind: String, source: Material, surface: int) -> Material:
	if source is BaseMaterial3D:
		if not _own_paints.has(source):
			var plain := source.duplicate() as BaseMaterial3D
			_own_paints[source] = plain
			_plain_paints.append(plain)
			for part: String in ["Halo", "Circuit", "Veil"]:
				if source.resource_name.contains(part):
					_pulses[part.to_lower() + ("_v2" if kind.ends_with("_v2") else "")] = [plain, plain.emission_energy_multiplier]
		return _own_paints[source]
	if source == null:
		push_error("%s surface %d has no material" % [kind, surface])
		return null
	if _own_paints.has(source):
		return _own_paints[source]
	var worn := source as ShaderMaterial
	# The diorama paints every model anew; equal paints are folded into one.
	var recipe := worn.shader.resource_path
	for param: Dictionary in worn.shader.get_shader_uniform_list():
		recipe += " %s=%s" % [param.name, worn.get_shader_parameter(param.name)]
	if not _named_paints.has(recipe):
		var copy := worn.duplicate() as ShaderMaterial
		_named_paints[recipe] = copy
		_adopt(copy)
	_own_paints[source] = _named_paints[recipe]
	return _named_paints[recipe]


static func _triangles_in(mesh: Mesh) -> int:
	var count := 0
	var shape := mesh as ArrayMesh
	for i in mesh.get_surface_count():
		var long := shape.surface_get_array_index_len(i)
		count += (long if long > 0 else shape.surface_get_array_len(i)) / 3
	return count


# Dressing

func _dress(id: String) -> void:
	var batch := {}                     # model -> Array of Transform3D
	var first := _solids.size()
	for piece: Array in DRESSING[id]:
		_set_down(batch, id, piece[0], Vector2(piece[1], piece[2]), deg_to_rad(piece[3]), piece[4])
	for arch: Array in ROOT_ARCHES.get(id, []):
		_raise_arch(batch, id, Vector2(arch[0], arch[1]), deg_to_rad(arch[2]), arch[3])
	_ring_with_boulders(batch, id)
	for kind: String in GROWTH[id]:
		for k in GROWTH[id][kind]:
			_grow(batch, id, kind, first)
	for kind: String in batch:
		var look := Look.new()
		look.home = region_roots[id]
		look.kind = kind
		var kept := []
		for k in batch[kind].size():
			if _is_refined(id, kind, k):
				look.places.append(batch[kind][k])
			else:
				kept.append(batch[kind][k])
		if not kept.is_empty():
			_draw_batch(look.home, kind, kept)
		if not look.places.is_empty():
			look.plain = _draw_batch(look.home, kind, look.places)
			_looks.append(look)
			_wear(look)


## Has version B something else for the k-th of its kind in a region?
func _is_refined(id: String, kind: String, k: int) -> bool:
	if not REFINED.has(kind):
		return false
	var spec: Dictionary = REFINED[kind]
	var every: int = spec.get("every", 1)
	return k % every == every - 1 and (not spec.has("in") or spec["in"].has(id))


## Shows the version that is on. A model that failed leaves version A standing.
func _wear(look: Look) -> void:
	var spec: Dictionary = REFINED[look.kind]
	if art_v2 and look.refined.is_empty():
		var sunk := []
		for place in look.places:
			sunk.append(place.translated(Vector3.DOWN * spec.sink))
		look.refined = _draw_batch(look.home, spec.model, sunk)
	var is_refined := art_v2 and not look.refined.is_empty()
	for node in look.refined:
		node.visible = is_refined
	for node in look.plain:
		node.visible = not is_refined or spec.has("keeps")


func _set_down(batch: Dictionary, id: String, kind: String, at: Vector2, yaw: float, size: float) -> void:
	# Settle into the lowest ground under it, so no side floats.
	var reach := 0.25
	if FOOTPRINTS.has(kind):
		reach = minf(maxf(FOOTPRINTS[kind][0][2], FOOTPRINTS[kind][0][3]) * size * 0.7, 1.2)
	var y := Layout.terrain_height(at.x, at.y)
	for k in 8:
		var p := at + Vector2.from_angle(k * TAU / 8.0) * reach
		y = minf(y, Layout.terrain_height(p.x, p.y))
	_stand(batch, id, kind, Transform3D(Basis(Vector3.UP, yaw) * size, Vector3(at.x, y, at.y)))
	if kind.begins_with("tree_"):
		trees.append([kind, at, size])


## Two roots on end that lean together, and a third laid over them.
func _raise_arch(batch: Dictionary, id: String, at: Vector2, yaw: float, size: float) -> void:
	const SPAN := 2.1
	const HEAD := 3.0
	var home := Transform3D(Basis(Vector3.UP, yaw), Vector3(at.x, Layout.terrain_height(at.x, at.y), at.y))
	if not batch.has("gnarled_root"):
		batch["gnarled_root"] = []
	for side: float in [-1.0, 1.0]:
		var lean := Basis(Vector3.BACK, PI * 0.5 + side * 0.16) * size
		batch["gnarled_root"].append(home * Transform3D(lean, Vector3(side * SPAN, HEAD * 0.45, 0.0)))
		_add_solid(id, home, [side * SPAN, 0.0, 0.5, 0.0, -0.6, HEAD - 0.1])
	batch["gnarled_root"].append(home * Transform3D(Basis.IDENTITY * size * 1.2, Vector3(0.0, HEAD, 0.0)))
	_add_solid(id, home, [0.0, 0.0, SPAN, 0.4, HEAD, HEAD + 0.6 * size])
	_placed += 3


## Notes a model's place and gives it its footprint, colliders and lamps.
func _stand(batch: Dictionary, id: String, kind: String, xf: Transform3D) -> void:
	if not batch.has(kind):
		batch[kind] = []
	batch[kind].append(xf)
	_placed += 1
	if kind == "loot_chest":
		chests[id] = xf.origin
	for spec: Array in FOOTPRINTS.get(kind, []):
		_add_solid(id, xf, spec)
	for spec: Array in LAMPS.get(kind, []):
		_add_lamp(id, xf * (spec[0] as Vector3), spec[1], spec[2], spec[3], spec.size() > 4)


func _add_solid(id: String, xf: Transform3D, spec: Array) -> void:
	var size := xf.basis.get_scale().x
	var middle := xf * Vector3(spec[0], 0.0, spec[1])
	var solid := Solid.new()
	solid.x = middle.x
	solid.z = middle.z
	solid.hx = spec[2] * size
	solid.hz = spec[3] * size
	solid.yaw = xf.basis.get_euler().y
	solid.turn = Vector2(cos(solid.yaw), sin(solid.yaw))
	solid.low = xf.origin.y + spec[4] * size
	solid.high = xf.origin.y + spec[5] * size
	_solids.append(solid)

	# A metre of slack covers any body that asks.
	var reach := Vector2(solid.hx, solid.hz).length() + 1.0
	for j in range(floori((solid.z - reach) / BUCKET), floori((solid.z + reach) / BUCKET) + 1):
		for i in range(floori((solid.x - reach) / BUCKET), floori((solid.x + reach) / BUCKET) + 1):
			var cell := Vector2i(i, j)
			if not _buckets.has(cell):
				_buckets[cell] = []
			_buckets[cell].append(solid)

	var shape: Shape3D
	if solid.hz == 0.0:
		var round_shape := CylinderShape3D.new()
		round_shape.radius = solid.hx
		round_shape.height = solid.high - solid.low
		shape = round_shape
	else:
		var box := BoxShape3D.new()
		box.size = Vector3(solid.hx * 2.0, solid.high - solid.low, solid.hz * 2.0)
		shape = box
	_collide(_shared_body if id == "" else _bodies[id], shape, Transform3D(Basis(Vector3.UP, solid.yaw),
		Vector3(solid.x, (solid.low + solid.high) * 0.5, solid.z)))


func _add_lamp(id: String, at: Vector3, color: Color, energy: float, reach: float, is_hero := false) -> void:
	var lamp := Lamp.new()
	lamp.home = id
	lamp.at = at
	lamp.color = color
	lamp.energy = energy
	lamp.reach = reach
	lamp.is_hero = is_hero
	lamp.is_flame = color == AMBER
	lamp.phase = fposmod(at.x * 1.7 + at.z * 2.3, TAU)
	_lamps.append(lamp)


## One node per mesh, however many copies stand in the pocket. Returns the nodes.
func _draw_batch(parent: Node3D, kind: String, places: Array) -> Array[Node3D]:
	var drawn: Array[Node3D] = []
	for part: Part in _model(kind):
		_triangles += part.triangles * places.size()
		var node: GeometryInstance3D
		if kind.begins_with("waystone_gateway") and part.title.contains("Glow"):
			for place: Transform3D in places:
				drawn.append(_hang_glow(parent, part, place))
			continue
		if places.size() == 1:
			var one := MeshInstance3D.new()
			one.mesh = part.mesh
			one.transform = places[0] * part.xf
			node = one
		else:
			var many := MultiMeshInstance3D.new()
			var copies := MultiMesh.new()
			copies.transform_format = MultiMesh.TRANSFORM_3D
			copies.mesh = part.mesh
			copies.instance_count = places.size()
			for k in places.size():
				copies.set_instance_transform(k, places[k] * part.xf)
			many.multimesh = copies
			node = many
		node.name = part.title
		if not part.casts:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(node, true)
		drawn.append(node)
		if kind in INTERACTIVE:
			_interactive_statics.append(node)
	return drawn


## The gateway's glow, with its ring cut loose so it can turn about its own middle.
func _hang_glow(parent: Node3D, part: Part, place: Transform3D) -> Node3D:
	var still := ArrayMesh.new()
	var ring := ArrayMesh.new()
	var hub := Vector3.ZERO
	for i in part.mesh.get_surface_count():
		var paint := part.mesh.surface_get_material(i)
		var arrays := part.mesh.surface_get_arrays(i)
		var into := still
		if paint.resource_name.contains("Halo"):
			into = ring
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var box := AABB(points[0], Vector3.ZERO)
			for p in points:
				box = box.expand(p)
			hub = box.get_center()
			for k in points.size():
				points[k] -= hub
			arrays[Mesh.ARRAY_VERTEX] = points
		into.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		into.surface_set_material(into.get_surface_count() - 1, paint)
	var front := _group("WaystoneFront", parent)
	front.transform = place * part.xf
	if still.get_surface_count() > 0:
		_show(front, "WaystoneGlow", still, null, false)
	var halo := _show(front, "WaystoneHalo", ring, null, false)
	halo.position = hub
	_halos.append(halo)
	return front


func _glow_waystone() -> void:
	for halo in _halos:
		halo.rotation.z = fposmod(_clock * 0.45, TAU)
	var beat := 0.5 + 0.5 * sin(_clock * 1.4)
	var shares := {
		"circuit": lerpf(0.9 + 0.1 * beat, 1.7 + 0.3 * beat, reveal),
		"halo": lerpf(0.85 + 0.3 * beat, 1.4 + 0.3 * beat, reveal),
		"veil": (0.75 + 0.5 * beat) * lerpf(1.0, 1.35, reveal),
	}
	for part: String in _pulses:
		_pulses[part][0].emission_energy_multiplier = _pulses[part][1] * shares[part.trim_suffix("_v2")]


## Broken rock along the foot of the rim, heavy in the north and west and low where the
## camera looks in.
func _ring_with_boulders(batch: Dictionary, id: String) -> void:
	const COUNT := 84
	for k in COUNT:
		var rng := RandomNumberGenerator.new()
		rng.seed = SEED + k * 97
		var way := Vector2.from_angle((k + rng.randf_range(-0.25, 0.25)) * TAU / COUNT)
		var at := way * 34.0
		while Layout.edge_distance(at.x, at.y) > 1.8:
			at += way * 0.1
		if Layout.get_region_at(at.x, at.y).id != id:
			continue
		var is_low := at.x > 30.0 and at.y > -20.0 or at.y > 30.0
		var size := rng.randf_range(0.32, 0.48) if is_low else rng.randf_range(0.65, 1.0)
		if _shore(at.x, at.y) < 2.4 * size + 0.5 or _near_solid(at, 2.0 * size) or _road_gap(at) < 2.2 * size + 0.4 \
				or _near_citadel(at, 2.2 * size):
			continue
		_set_down(batch, id, "cliff_boulder", at, rng.randf_range(0.0, TAU), size)


## Plants one thing: undergrowth beside something that stands in the region, reeds along a
## bank, or a tree with room to spread. `first` is where the region's own solids begin.
func _grow(batch: Dictionary, id: String, kind: String, first: int) -> void:
	var region := Layout.get_region(id)
	var is_reed := kind == "bog_reeds"
	var sizes: Vector2 = SIZES.get(kind, COMMON_SIZE)
	var trunk: float = FOOTPRINTS[kind][0][2] if FOOTPRINTS.has(kind) else 0.0
	for turn in 3000:
		var size := _rng.randf_range(sizes.x, sizes.y)
		var at: Vector2 = region.center + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * GROWTH_REACH * sqrt(_rng.randf())
		if is_reed:
			at = _some_bank()
		elif trunk == 0.0 and _rng.randf() < 0.75:
			var beside := _solids[_rng.randi_range(first, _solids.size() - 1)]
			at = Vector2(beside.x, beside.z) + Vector2.from_angle(_rng.randf_range(0.0, TAU)) \
				* (maxf(beside.hx, beside.hz) + _rng.randf_range(0.4, 1.3))
		if Layout.get_region_at(at.x, at.y).id != id or Layout.edge_distance(at.x, at.y) < (3.0 if trunk > 0.0 else 2.2):
			continue
		if Layout.slope_at(at.x, at.y) > (1.7 if is_reed else 0.8) or at.distance_to(COURT) < COURT_CLEAR:
			continue
		if trunk > 0.0:
			var crown: Vector2 = CROWNS.get(kind, Vector2.ZERO) * size
			if maxf(absf(at.x), absf(at.y)) < OLD_POCKETS or at.distance_to(region.center) < 2.5 or _near_citadel(at, maxf(crown.x, trunk * size) + 0.6):
				continue
			if _road_gap(at) < trunk * size + 0.5 or _shore(at.x, at.y) < trunk * size + 0.6 or _near_deck(at, 1.5):
				continue
			if _near_solid(at, trunk * size + 1.5) or _on_plaza(at, 1.5) \
					or crown.y > 0.0 and _is_in_view(at, Layout.terrain_height(at.x, at.y) + crown.y, crown.x):
				continue
		else:
			# Reeds stand with their feet in the shallows, the rest keeps back from the bank.
			var shore := _shore(at.x, at.y)
			if (shore < -0.25 or shore > 0.45) if is_reed else shore < 0.95:
				continue
			if _worn_at(at) > 0.05 or _near_citadel(at, 0.6) or _near_deck(at, 0.5) or _near_solid(at, 0.4) \
					or _on_plaza(at, 0.3):
				continue
		_set_down(batch, id, kind, at, _rng.randf_range(0.0, TAU), size)
		return
	push_error("no room for %s in %s" % [kind, id])


## Somewhere on the bank of the lower river, the cove or the fen brook.
func _some_bank() -> Vector2:
	var lines: Array[Array] = [Layout.EAST_RIVER, Layout.SOUTH_RIVER, Layout.COVE_POOL, Layout.FEN_BROOK]
	var line := lines[_rng.randi() % lines.size()]
	var bend := _rng.randi() % (line.size() - 1)
	var here: Vector3 = line[bend].lerp(line[bend + 1], _rng.randf())
	var way := Vector2(line[bend + 1].x - line[bend].x, line[bend + 1].y - line[bend].y).normalized()
	return Vector2(here.x, here.y) + way.orthogonal() * (here.z + _rng.randf_range(-0.2, 0.4)) * (1.0 if _rng.randf() < 0.5 else -1.0)


## Would a crown this high and wide hide one of the great views from the lookout?
func _is_in_view(at: Vector2, top: float, wide: float) -> bool:
	const EYES := 0.95
	var way := at - Vector2(LOOKOUT_SPOT.x, LOOKOUT_SPOT.z)
	var far := way.length()
	var bearing := rad_to_deg(way.angle())
	var spare := rad_to_deg(wide / far)
	return VIEWS.any(func(view: Vector3) -> bool:
		return bearing > view.x - spare and bearing < view.y + spare and top > LOOKOUT_SPOT.y + EYES + view.z * far)


## Metres from the nearest path's edge, negative on it.
func _road_gap(at: Vector2) -> float:
	var gap := INF
	for road in Layout.ROADS:
		for k in road.line.size() - 1:
			gap = minf(gap, at.distance_to(Geometry2D.get_closest_point_to_segment(at, road.line[k], road.line[k + 1])) - road.half)
	return gap


func _near_solid(at: Vector2, margin: float) -> bool:
	return _solids_near(at.x, at.y).any(func(solid: Solid) -> bool: return solid.touches(at.x, at.y, margin))


## The first two tests only save asking the whole outline.
func _near_citadel(at: Vector2, margin: float) -> bool:
	return at.x > -16.0 and at.y < 16.0 and Layout.citadel_distance(at.x, at.y) < margin


func _near_deck(at: Vector2, margin: float) -> bool:
	for deck in Layout.DECKS:
		var on := Layout.on_deck(deck, at.x, at.y)
		var long := _deck_length(deck)
		if on.x * long > -margin * 2.0 and (on.x - 1.0) * long < margin * 2.0 and absf(on.y) < deck.half + margin:
			return true
	return false


## Metres to the nearest water's edge, whichever it is.
func _shore(x: float, z: float) -> float:
	var past := minf(Layout.lower_shore(x, z), Layout._course(Layout.UPPER_RIVER, x, z).x)
	return minf(past, minf(Layout._course(Layout.FEN_BROOK, x, z).x, Layout._course(Layout.TARN, x, z).x))


# Ground

## Raises the lookout out of the shared ground, before anything stands on it.
## Heights are set, not added, so a second world on the same ground changes nothing.
func _sculpt() -> void:
	var grid := Layout.heights()
	for j in Layout.ROWS:
		for i in Layout.COLUMNS:
			var x := i * Layout.CELL + Layout.WEST
			var z := j * Layout.CELL + Layout.NORTH
			var k := j * Layout.COLUMNS + i
			if x >= LOOKOUT.west and x <= LOOKOUT.east and z >= LOOKOUT.foot and z <= LOOKOUT.south:
				grid[k] = lerpf(LOOKOUT.low, LOOKOUT.high, clampf(inverse_lerp(LOOKOUT.foot, LOOKOUT.north, z), 0.0, 1.0))
	Layout._heights = grid


## How worn each point of the ground's grid is. Layout.road_weight() says the same of any one
## spot, but asks every path; here each path only visits its own surroundings.
func _wear_paths() -> void:
	const CORNER := Vector2(Layout.WEST, Layout.NORTH)
	_worn.resize(Layout.COLUMNS * Layout.ROWS)
	for road in Layout.ROADS:
		var reach: float = road.half * 1.35
		for m in road.line.size() - 1:
			var a: Vector2 = road.line[m]
			var b: Vector2 = road.line[m + 1]
			var low := ((a.min(b) - Vector2.ONE * reach - CORNER) / Layout.CELL).ceil()
			var high := ((a.max(b) + Vector2.ONE * reach - CORNER) / Layout.CELL).floor()
			for j in range(int(low.y), int(high.y) + 1):
				for i in range(int(low.x), int(high.x) + 1):
					var at := Vector2(i, j) * Layout.CELL + CORNER
					var away := at.distance_to(Geometry2D.get_closest_point_to_segment(at, a, b))
					var k := j * Layout.COLUMNS + i
					_worn[k] = maxf(_worn[k], 1.0 - smoothstep(road.half * 0.75, reach, away))


func _worn_at(at: Vector2) -> float:
	var cell := ((at - Vector2(Layout.WEST, Layout.NORTH)) / Layout.CELL).round()
	return _worn[int(cell.y) * Layout.COLUMNS + int(cell.x)]


func _build_ground() -> void:
	_wear_paths()
	var grid := Layout.heights()
	const SIDE := Layout.COLUMNS
	const CELL := Layout.CELL
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var noise := FastNoiseLite.new()
	noise.seed = SEED + 1
	noise.frequency = 0.11
	for j in Layout.ROWS:
		for i in SIDE:
			var x := i * CELL + Layout.WEST
			var z := j * CELL + Layout.NORTH
			points.append(Vector3(x, grid[j * SIDE + i], z))
			var dx := grid[j * SIDE + mini(i + 1, SIDE - 1)] - grid[j * SIDE + maxi(i - 1, 0)]
			var dz := grid[mini(j + 1, Layout.ROWS - 1) * SIDE + i] - grid[maxi(j - 1, 0) * SIDE + i]
			normals.append(Vector3(-dx, 2.0 * CELL, -dz).normalized())
			# Woodland floor in the hollow, the briars and the fen, mud by the cove and the brook,
			# open turf at the heart of the east and up on the moor.
			var patch := noise.get_noise_2d(x, z)
			var wood := (1.0 - smoothstep(-3.0, 0.0, x)) * lerpf(0.95, 0.45, smoothstep(-1.0, 5.0, z))
			var mud := (1.0 - smoothstep(0.9, 2.4, Layout.lower_shore(x, z))) * (1.0 - smoothstep(-2.0, 0.5, x)) \
				* smoothstep(7.0, 10.0, z)
			if x > 16.0 and z > -4.0:
				wood = 0.6 * smoothstep(17.0, 24.0, x) * smoothstep(-4.0, 3.0, z)
				mud = 1.0 - smoothstep(0.3, 1.8, Layout._course(Layout.FEN_BROOK, x, z).x)
			wood *= 1.0 - smoothstep(-34.0, -42.0, z)
			var gate := Layout.to_citadel(x, z)
			var yard := Layout._outside(Layout.APPROACH, gate.x, gate.y)
			var worn := maxf(_worn[j * SIDE + i], (1.0 - smoothstep(0.0, 1.5, yard)) * 0.6)
			colors.append(Color(worn, clampf(wood + patch * 0.6, 0.0, 1.0) * (1.0 - worn),
				mud * 0.85 * (1.0 - worn), 0.0))
	var faces := PackedVector3Array()
	var order := PackedInt32Array()
	for j in Layout.ROWS - 1:
		for i in SIDE - 1:
			var a := j * SIDE + i
			var b := a + 1
			var c := a + SIDE
			var d := c + 1
			if maxf(maxf(points[a].y, points[b].y), maxf(points[c].y, points[d].y)) <= Layout.ABYSS + 0.01:
				continue
			for k: int in [a, b, d, a, d, c]:
				order.append(k)
				faces.append(points[k])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var paint := Mats.make_terrain_material()
	_adopt(paint)
	_show(_terrain_base, "Ground", mesh, paint, true)

	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	_collide(_shared_body, shape, Transform3D.IDENTITY)


# Bridges, stairs and paving

## The modelled decks, and something solid under every deck.
func _build_decks() -> void:
	var batch := {}
	for deck in Layout.DECKS:
		var middle: Vector3 = (deck.from + deck.to) * 0.5
		if deck.kind == "bridge":
			# The model's own middle is where its two arms meet.
			var share := -Island.BRIDGE_U0 / (Island.BRIDGE_U1 - Island.BRIDGE_U0)
			middle = (deck.from as Vector3).lerp(deck.to, share)
			middle.y = deck.from.y
			var xf := Transform3D(Basis(Vector3.UP, _deck_yaw(deck)), middle)
			_stand(batch, "", "bridge", xf)
			for post in BRIDGE_POSTS:
				var y := Island.bridge_height(post.x) + 0.77
				_add_lamp("", xf * Vector3(post.x, y, post.y * 1.185), AMBER, 2.0, 5.0)
		elif deck.kind == "boardwalk":
			_stand(batch, "", "boardwalk_span", Transform3D(Basis(Vector3.UP, _deck_yaw(deck)), middle))
		_collide_deck(deck)
	for kind: String in batch:
		_draw_batch(_terrain_base, kind, batch[kind])


func _collide_deck(deck: Dictionary) -> void:
	var pieces := 14 if deck.kind == "bridge" else 6
	var kerb := _kerb_height(deck)
	const THICK := 0.5
	for k in pieces:
		var a := _deck_spot(deck, float(k) / pieces, 0.0)
		var b := _deck_spot(deck, (k + 1.0) / pieces, 0.0)
		var tilt := _along(a, b)
		var box := BoxShape3D.new()
		box.size = Vector3(deck.half * 2.0, THICK, a.distance_to(b) + 0.01)
		_collide(_shared_body, box, Transform3D(tilt, (a + b) * 0.5 - tilt.y * THICK * 0.5))
		if kerb <= 0.0:
			continue
		for side: float in [-1.0, 1.0]:
			var rail := BoxShape3D.new()
			rail.size = Vector3(0.2, kerb + 0.1, a.distance_to(b) + 0.02)
			_collide(_shared_body, rail, Transform3D(tilt,
				(a + b) * 0.5 + tilt.x * side * (deck.half - 0.1) + tilt.y * (kerb - 0.1) * 0.5))


func _kerb_height(deck: Dictionary) -> float:
	return {"bridge": 0.42, "causeway": 0.40, "stair": 0.26}.get(deck.kind, 0.0)


func _build_stonework() -> void:
	var kit := Builder.Kit.new(STONE)
	for deck in Layout.DECKS:
		if deck.kind == "stair":
			_lay_stair(kit, deck)
		elif deck.kind == "causeway":
			_lay_causeway(kit, deck, "mossy" if deck.id == "crossing" else "kerb")
	for k in PLAZAS.size():
		_pave(kit, PLAZAS[k], PLAZAS.slice(0, k))
	_inlay_compass()
	_lay_cascade_lip(kit)
	_lay_lookout(kit)
	var group := _group("Stonework", _terrain_base)
	for m in kit.commit(group):
		_adopt(m)
	for node: MeshInstance3D in group.get_children():
		_triangles += _triangles_in(node.mesh)


func _lay_stair(kit: Builder.Kit, deck: Dictionary) -> void:
	var long := _deck_length(deck)
	var steps := maxi(2, roundi(absf(deck.to.y - deck.from.y) / 0.155))
	var tread := long / steps
	var basis := _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z))
	var wide: float = deck.half * 2.0 - 0.36
	for k in steps:
		var top := _deck_spot(deck, (k + 0.5) / steps, 0.0)
		kit.on("riser").box(top + Vector3.DOWN * 0.41, Vector3(wide, 0.72, tread), basis)
		kit.on("cobble").box(top + Vector3.DOWN * 0.025 - basis.z * 0.02, Vector3(wide, 0.05, tread + 0.04), basis)
	var tilt := _along(deck.from, deck.to)
	var middle: Vector3 = (deck.from + deck.to) * 0.5
	var slant: float = deck.from.distance_to(deck.to)
	for side: float in [-1.0, 1.0]:
		var foot: Vector3 = middle + tilt.x * side * (deck.half - 0.1)
		kit.on("kerb").box(foot + tilt.y * -0.22, Vector3(0.2, 0.84, slant + 0.1), tilt, 0.0, 0.30)
		kit.on("trim").box(foot + tilt.y * 0.23, Vector3(0.27, 0.08, slant + 0.16), tilt, 0.02)
		for end: Vector3 in [deck.from, deck.to]:
			var post: Vector3 = end + basis.x * side * (deck.half - 0.1)
			kit.on("kerb").box(post + Vector3.UP * 0.02, Vector3(0.32, 0.92, 0.32), basis, 0.0, 0.30)
			kit.on("trim").box(post + Vector3.UP * 0.53, Vector3(0.40, 0.10, 0.40), basis, 0.03)


## A stone span with one low arch over the water and uneven kerbs.
func _lay_causeway(kit: Builder.Kit, deck: Dictionary, stone: String) -> void:
	const PIECES := 26
	var long := _deck_length(deck)
	var level := Layout.UPPER_LEVEL if deck.id == "crossing" else Layout.LOWER_LEVEL
	var reach := long * 0.5 - 1.0
	var out: float = deck.half - 0.02
	var tops: Array[Vector3] = []
	var under := PackedFloat32Array()
	for k in PIECES + 1:
		var t := float(k) / PIECES
		var top := _deck_spot(deck, t, 0.0)
		var off := absf(t - 0.5) * long / reach
		var crown := Layout.deck_profile(deck, 0.5) - 0.42
		var spring := level - 0.5
		tops.append(top)
		under.append(level - 1.6 if off >= 1.0 else lerpf(spring, crown, sqrt(1.0 - off * off)))
	var basis := _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z))
	for k in PIECES:
		var a := tops[k]
		var b := tops[k + 1]
		var c := Vector3(b.x, under[k + 1], b.z)
		var d := Vector3(a.x, under[k], a.z)
		for side: float in [-1.0, 1.0]:
			var over := basis.x * side * out
			kit.on(stone).face([a + over, b + over, c + over, d + over], over)
		var wing := basis.x * out
		kit.on("riser").face([d - wing, d + wing, c + wing, c - wing], Vector3.DOWN)
		# A bed under the flags, or the water would show in the joints.
		var bed := Vector3.DOWN * 0.08
		kit.on("riser").face([a - wing + bed, a + wing + bed, b + wing + bed, b - wing + bed], Vector3.UP)
	# Broad flags, each a touch out of line.
	var flags := roundi(long / 0.62)
	for k in flags:
		var top := _deck_spot(deck, (k + 0.5) / flags, 0.0)
		var tilt := _along(_deck_spot(deck, float(k) / flags, 0.0), _deck_spot(deck, (k + 1.0) / flags, 0.0))
		var split := _rng.randf_range(-0.35, 0.35)
		var wide := out - 0.2
		for part: Vector2 in [Vector2(-wide, split), Vector2(split, wide)]:
			kit.on("cobble").box(top + tilt.x * (part.x + part.y) * 0.5 + tilt.y * -0.05,
				Vector3(part.y - part.x - 0.035, 0.12, long / flags - 0.035), tilt, 0.02)
	var blocks := roundi(long / 0.95)
	for side: float in [-1.0, 1.0]:
		for k in blocks:
			var at := _deck_spot(deck, (k + 0.5) / blocks, side * (deck.half - 0.1))
			var is_post := k == 0 or k == blocks - 1
			var high := 0.62 if is_post else 0.32 + _rng.randf_range(-0.04, 0.04)
			var thick := 0.30 if is_post else 0.22
			kit.on(stone).box(at + Vector3.UP * (high * 0.5 - 0.06), Vector3(thick, high + 0.12, long / blocks - 0.03),
				basis, 0.0, 0.30)
			kit.on("trim").box(at + Vector3.UP * (high + 0.03), Vector3(thick + 0.08, 0.08, long / blocks), basis, 0.02)


## Round floors of fitted cobbles: middle, radius.
const PLAZAS: Array[Vector3] = [Vector3(12.2, 16.2, 9.6), Vector3(8.0, -8.4, 3.6),
	# From the terrace to the citadel's gate.
	Vector3(10.9, -10.9, 2.5), Vector3(13.4, -13.4, 2.5),
	# The northern waystone, the standing stones and the abbey's sunken nave.
	Vector3(-14.0, -58.0, 2.9), Vector3(-18.0, -52.0, 2.7), Vector3(-15.0, 33.6, 3.5)]


func _on_plaza(at: Vector2, margin: float) -> bool:
	return PLAZAS.any(func(plaza: Vector3) -> bool:
		return at.distance_to(Vector2(plaza.x, plaza.y)) < plaza.z + margin)


## Stones that an earlier floor already covers are left out.
func _pave(kit: Builder.Kit, plaza: Vector3, laid: Array[Vector3]) -> void:
	# Broader slabs for the great court.
	var cobble := 0.8 if plaza.z > 6.0 else 0.5
	var middle := Vector2(plaza.x, plaza.y)
	var side := ceili(plaza.z * 2.0 / cobble) + 6
	var sites := PackedVector2Array()
	for j in side:
		for i in side:
			sites.append(middle + Vector2(i - side * 0.5 + _rng.randf_range(-0.32, 0.32),
				j - side * 0.5 + _rng.randf_range(-0.32, 0.32)) * cobble)
	var top := Layout.terrain_height(middle.x, middle.y) + 0.025
	for k in sites.size():
		if sites[k].distance_to(middle) > plaza.z or _near_solid(sites[k], 0.0) or _near_deck(sites[k], 0.0):
			continue
		if laid.any(func(other: Vector3) -> bool: return sites[k].distance_to(Vector2(other.x, other.y)) < other.z + cobble * 0.6):
			continue
		# None hang over a bank.
		if absf(Layout.terrain_height(sites[k].x, sites[k].y) + 0.025 - top) > 0.05 or _shore(sites[k].x, sites[k].y) < 1.0:
			continue
		var cell := Island.voronoi_cell(sites, k, side, cobble)
		var ring := PackedVector3Array()
		var lift := _rng.randf_range(0.0, 0.012)
		for p: Vector2 in cell.poly:
			# Drawn in a little, so dark joints show between the stones.
			var q: Vector2 = cell.site.lerp(p, 0.93)
			ring.append(Vector3(q.x, top + lift, q.y))
		kit.on("cobble").face(ring, Vector3.UP)
		for e in ring.size():
			if sites[cell.near[e]].distance_to(middle) <= plaza.z:
				continue
			var a := ring[e]
			var b := ring[(e + 1) % ring.size()]
			var out := (a + b) * 0.5 - Vector3(cell.site.x, a.y, cell.site.y)
			var drop := out.normalized() * 0.03 + Vector3.DOWN * 0.16
			kit.on("trim").face([a, b, b + drop, a + drop], out)


## The golden compass in the floor of the court, a hair above its stones.
func _inlay_compass() -> void:
	const PIECES := 72
	const LIFT := 0.045
	var middle := Vector3(COURT.x, Layout.terrain_height(COURT.x, COURT.y) + LIFT, COURT.y)
	var brush := Builder.Brush.new()
	for ring in COMPASS_RINGS:
		for k in PIECES:
			var a := Vector3.FORWARD.rotated(Vector3.UP, k * TAU / PIECES)
			var b := Vector3.FORWARD.rotated(Vector3.UP, (k + 1) * TAU / PIECES)
			var near := ring.x - ring.y * 0.5
			var far := ring.x + ring.y * 0.5
			brush.face([middle + a * near, middle + b * near, middle + b * far, middle + a * far], Vector3.UP)
	for point in COMPASS_POINTS:
		var way := Vector3.FORWARD.rotated(Vector3.UP, -deg_to_rad(point.x))
		var side := way.cross(Vector3.UP) * point.w
		var waist := middle + way * lerpf(point.y, point.z, 0.3)
		# Above the rings it crosses.
		var over := Vector3.UP * 0.004
		brush.face([middle + way * point.y + over, waist + side + over, middle + way * point.z + over, waist - side + over], Vector3.UP)
	var gold := Mats.get_material("PM_Gold").duplicate() as ShaderMaterial
	_adopt(gold)
	_show(_terrain_base, "CourtCompass", brush.mesh(), gold, false)


## Worn blocks the upper river spills between.
func _lay_cascade_lip(kit: Builder.Kit) -> void:
	for k in 7:
		var x := -3.35 + k * 0.66
		var shy := absf(k - 3.0) / 3.0
		var size := Vector3(0.62, 0.9, 0.7 + _rng.randf_range(-0.1, 0.1))
		var turn := Basis(Vector3.UP, _rng.randf_range(-0.12, 0.12))
		kit.on("riser").box(Vector3(x, Layout.UPPER_LEVEL - 0.52 + shy * shy * 0.55, Layout.CASCADE_LIP_Z - 0.25),
			size, turn, 0.05)


## The lookout's steps, flags, retaining walls and parapet.
func _lay_lookout(kit: Builder.Kit) -> void:
	const STEPS := 8
	const THICK := 0.3
	const PARAPET := 0.5
	# The walls stand just outside the raised ground and hide its steep sides.
	var west: float = LOOKOUT.west - THICK * 0.4
	var east: float = LOOKOUT.east + THICK * 0.4
	var south: float = LOOKOUT.south + THICK * 0.4
	var high: float = LOOKOUT.high
	var wide := east - west - THICK
	var middle := (west + east) * 0.5
	var tread: float = (LOOKOUT.north - LOOKOUT.foot) / STEPS
	for k in STEPS:
		var top := Vector3(middle, lerpf(LOOKOUT.low, high, (k + 0.5) / STEPS) + 0.05, LOOKOUT.foot + (k + 0.5) * tread)
		kit.on("riser").box(top + Vector3.DOWN * 0.31, Vector3(wide, 0.52, tread))
		kit.on("cobble").box(top + Vector3(0.0, -0.025, -0.02), Vector3(wide, 0.05, tread + 0.04))
	var flag := Vector2(wide / 4.0, (south - THICK * 0.5 - LOOKOUT.north) / 3.0)
	for j in 3:
		for i in 4:
			kit.on("cobble").box(Vector3(west + THICK * 0.5 + (i + 0.5) * flag.x, high - 0.03, LOOKOUT.north + (j + 0.5) * flag.y),
				Vector3(flag.x - 0.03, 0.10, flag.y - 0.03), Basis.IDENTITY, 0.02)

	var back: float = LOOKOUT.foot + 0.85
	var long := (south - back) * 0.5
	# x, z, half width, half depth, foot
	var walls: Array[Array] = [
		[middle, south, (east - west + THICK) * 0.5, THICK * 0.5, 0.3],
		[west, south - long, THICK * 0.5, long, 0.9],
		[east, south - long, THICK * 0.5, long, 0.9],
	]
	for wall in walls:
		var tall: float = high + PARAPET - wall[4]
		kit.on("kerb").box(Vector3(wall[0], wall[4] + tall * 0.5, wall[1]), Vector3(wall[2] * 2.0, tall, wall[3] * 2.0),
			Basis.IDENTITY, 0.0, 0.30)
		kit.on("trim").box(Vector3(wall[0], high + PARAPET + 0.03, wall[1]),
			Vector3(wall[2] * 2.0 + 0.1, 0.1, wall[3] * 2.0 + 0.1), Basis.IDENTITY, 0.03)
		_add_solid("", Transform3D(Basis.IDENTITY, Vector3(wall[0], 0.0, wall[1])),
			[0.0, 0.0, wall[2], wall[3], wall[4], high + PARAPET + 0.08])
	for k in 4:
		kit.on("riser").box(Vector3(lerpf(west, east, k / 3.0), 1.2, south + 0.26), Vector3(0.42, 2.0, 0.5), Basis.IDENTITY, 0.18)
	for x: float in [west, east]:
		for z: float in [south, back]:
			kit.on("kerb").box(Vector3(x, high + 0.3, z), Vector3(0.42, 0.9, 0.42), Basis.IDENTITY, 0.0, 0.30)
			kit.on("trim").box(Vector3(x, high + 0.8, z), Vector3(0.52, 0.12, 0.52), Basis.IDENTITY, 0.04)


func _deck_length(deck: Dictionary) -> float:
	return Vector2(deck.to.x - deck.from.x, deck.to.z - deck.from.z).length()


## Turns a model's +X to run from one end of the deck to the other.
func _deck_yaw(deck: Dictionary) -> float:
	return atan2(-(deck.to.z - deck.from.z), deck.to.x - deck.from.x)


func _deck_spot(deck: Dictionary, t: float, side: float) -> Vector3:
	var at: Vector3 = (deck.from as Vector3).lerp(deck.to, t)
	at.y = Layout.deck_profile(deck, t)
	return at + _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z)).x * side


## Axes with Z running from `a` to `b` and X level across it.
static func _along(a: Vector3, b: Vector3) -> Basis:
	var ahead := (b - a).normalized()
	var across := Vector3.UP.cross(ahead).normalized()
	return Basis(across, ahead.cross(across), ahead)


# Water

func _build_water() -> void:
	var river := Mats.make_water_material({"flow_speed": 1.3})
	_adopt(river)
	_lay_sheet("UpperRiver", river, Rect2(-4.4, -18.8, 6.0, 14.0), _upper_course, Layout.UPPER_LEVEL, -17.8)
	# The two arms of the lower water, cut where one grid runs into the other.
	_lay_sheet("CobaltRiver", river, Rect2(-9.2, -4.4, 38.4, 12.8), _lower_course, Layout.LOWER_LEVEL, -3.8)
	_lay_sheet("SouthArm", river, Rect2(-9.2, 8.4, 12.8, 32.8), _lower_course, Layout.LOWER_LEVEL, -3.8)
	_lay_sheet("Tarn", river, Rect2(-5.2, -26.0, 7.2, 6.8), _tarn_course, Layout.FEEDER_LEVEL, INF)
	_lay_sheet("FenBrook", river, Rect2(19.2, 4.4, 8.0, 29.2), _brook_course, NAN, INF)

	var falls := ShaderMaterial.new()
	falls.shader = load(FALL_SHADER)
	falls.set_shader_parameter("is_waterfall", 1.0)
	falls.set_shader_parameter("reveal", 0.0)
	falls.set_shader_parameter("clock", 0.0)
	falls.render_priority = 1
	reveal_materials.append(falls)
	_fall_paints.append(falls)
	var splash := Mats.make_water_material({"is_splash": 1.0})
	splash.render_priority = 2
	_adopt(splash)

	# The twins drop from the tarn's bluff, the cascade joins the two rivers, the southern arm
	# runs off the island into the dark, and the eastern one in under the mountain.
	_hang_fall("WestFall", falls, Vector3(-2.55, Layout.FEEDER_LEVEL, -18.72), 0.0, 1.05, Layout.UPPER_LEVEL, 0.8)
	_hang_fall("EastFall", falls, Vector3(-0.67, Layout.FEEDER_LEVEL, -18.72), 0.0, 1.05, Layout.UPPER_LEVEL, 0.8)
	_hang_fall("Cascade", falls, Vector3(-1.37, Layout.UPPER_LEVEL, Layout.CASCADE_LIP_Z), 0.0, 3.0,
		Layout.LOWER_LEVEL, 0.65)
	_hang_fall("SouthOutfall", falls, Vector3(-1.2, Layout.LOWER_LEVEL, Layout.OUTFALL), 0.0, 2.9, -4.6, 0.9)
	_spread_splash("TwinSplash", splash, Vector3(-1.6, Layout.UPPER_LEVEL + 0.04, -17.75), Vector2(1.7, 0.9))
	_spread_splash("CascadeSplash", splash, Vector3(-1.37, Layout.LOWER_LEVEL + 0.04, -3.9), Vector2(1.9, 1.1))


## A flat sheet that runs a little way in under the banks, which hide its ragged edge.
## `course` tells how the water runs at a spot, `foot` is the z where a fall churns it. A
## `level` of NAN is the fen brook's, which slopes.
func _lay_sheet(title: String, paint: Material, area: Rect2, course: Callable, level: float, foot: float) -> void:
	const STEP := 0.4
	var cols := roundi(area.size.x / STEP) + 1
	var rows := roundi(area.size.y / STEP) + 1
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	var banks := PackedVector2Array()
	var depths := PackedVector2Array()
	for j in rows:
		for i in cols:
			var x := area.position.x + i * STEP
			var z := area.position.y + j * STEP
			var run: Vector4 = course.call(x, z)
			var y := Layout.fen_level(Layout.lower_shore(x, z)) if is_nan(level) else level
			points.append(Vector3(x, y, z))
			colors.append(Color(0.5 + run.z * 0.5, 0.5 + run.w * 0.5, 0.0))
			banks.append(Vector2(run.x, run.y))
			var churn := exp(-pow((z - foot) / 1.1, 2.0)) if absf(x + 1.4) < 2.4 else 0.0
			depths.append(Vector2(maxf(y - Layout.terrain_height(x, z), 0.0), churn))
	var order := PackedInt32Array()
	for j in rows - 1:
		for i in cols - 1:
			var a := j * cols + i
			var corners := [a, a + 1, a + cols + 1, a, a + cols + 1, a + cols]
			if corners.any(func(k: int) -> bool: return banks[k].x < 0.1):
				order.append_array(PackedInt32Array(corners))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = banks
	arrays[Mesh.ARRAY_TEX_UV2] = depths
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_show(_water, title, mesh, paint, false)


func _upper_course(x: float, z: float) -> Vector4:
	return Layout._course(Layout.UPPER_RIVER, x, z)


## The arm of the lower water that owns a spot. Distances run on from the basin, so the
## ripples meet where the arms part.
func _lower_course(x: float, z: float) -> Vector4:
	var east := Layout._course(Layout.EAST_RIVER, x, z)
	var south := Layout._course(Layout.SOUTH_RIVER, x, z)
	south.y += 2.1
	var pool := Layout._course(Layout.COVE_POOL, x, z)
	if pool.x < minf(east.x, south.x):
		return Vector4(pool.x, 18.2 - pool.y, 0.0, 0.0)
	return east if east.x < south.x else south


## The brook as far as the river's own sheet.
func _brook_course(x: float, z: float) -> Vector4:
	var run := Layout._course(Layout.FEN_BROOK, x, z)
	if Layout.lower_shore(x, z) < 0.1:
		run.x = maxf(run.x, 0.1)
	return run


func _tarn_course(x: float, z: float) -> Vector4:
	var best := Layout._course(Layout.TARN, x, z)
	for line: Array[Vector3] in [Layout.WEST_BROOK, Layout.EAST_BROOK]:
		var run := Layout._course(line, x, z)
		if run.x < best.x:
			best = run
	return best


## A sheet falling from `lip`, thrown forward (yaw 0 is south) by up to `throw`.
func _hang_fall(title: String, paint: Material, lip: Vector3, yaw: float, wide: float, foot: float, throw: float) -> void:
	const RIBS := 10
	var turn := Basis(Vector3.UP, yaw)
	# Metres before the lip or shares of the throw past it, then share of the drop.
	var curve: Array[Vector2] = [Vector2(-1.3, 0.0), Vector2(-0.12, 0.0), Vector2(0.22, 0.07), Vector2(0.46, 0.25),
		Vector2(0.74, 0.55), Vector2(1.0, 1.02)]
	var drop := lip.y - foot
	var run := PackedFloat32Array([0.0])
	for k in range(1, curve.size()):
		run.append(run[-1] + Vector2(curve[k].x - curve[k - 1].x, (curve[k].y - curve[k - 1].y) * drop).length())
	var brush := Builder.Brush.new()
	for r in RIBS:
		for k in range(1, curve.size()):
			var points := PackedVector3Array()
			var uvs := PackedVector2Array()
			for c: Vector2i in [Vector2i(r, k - 1), Vector2i(r + 1, k - 1), Vector2i(r + 1, k), Vector2i(r, k)]:
				var s := float(c.x) / RIBS
				var bend := curve[c.y]
				var ahead := bend.x if bend.x < 0.0 else bend.x * throw
				ahead += 0.10 * sin(s * PI) * float(c.y > 2) + 0.05 * sin(c.x * 2.4) * float(c.y > 1)
				points.append(lip + turn * Vector3((s - 0.5) * wide, 0.015 - bend.y * drop, ahead))
				uvs.append(Vector2(s, run[c.y] / run[-1]))
			brush.face_uv(points, uvs, turn.z + Vector3.UP * 0.6)
	_show(_water, title, brush.mesh(), paint, false)


func _spread_splash(title: String, paint: Material, at: Vector3, reach: Vector2) -> void:
	const PARTS := 20
	var brush := Builder.Brush.new()
	for k in PARTS:
		var a := k * TAU / PARTS
		var b := (k + 1) * TAU / PARTS
		brush.face_uv([at, at + Vector3(cos(a) * reach.x, 0.0, sin(a) * reach.y),
			at + Vector3(cos(b) * reach.x, 0.0, sin(b) * reach.y)],
			[Vector2((k + 0.5) / PARTS, 0.0), Vector2(float(k) / PARTS, 1.0), Vector2((k + 1.0) / PARTS, 1.0)], Vector3.UP)
	_show(_water, title, brush.mesh(), paint, false)


# Lights

func _make_light_pool() -> void:
	_slots.resize(POOL_SIZE)
	_levels.resize(POOL_SIZE)
	for k in POOL_SIZE:
		var light := OmniLight3D.new()
		light.name = "Light_%d" % k
		light.light_specular = 0.3
		light.omni_attenuation = 1.2
		light.shadow_enabled = k < SHADOW_LIGHTS
		if light.shadow_enabled:
			light.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
			light.shadow_bias = 0.06
		light.visible = false
		add_child(light)
		light_pool.append(light)


## Lends the pooled lights to the nearest lamps. A light fades out before it moves on.
func _update_lights(dt: float) -> void:
	_pick_wait -= dt
	var jumped := _focus.distance_to(_light_focus) > LIGHT_JUMP or not _light_focus.is_finite()
	_light_focus = _focus
	if jumped or _pick_wait <= 0.0:
		_pick_wait = LIGHT_PICK_EVERY
		_pick_lamps()
	for k in light_pool.size():
		var wanted := _wanted_heroes if k < SHADOW_LIGHTS else _wanted
		var kept := _slots[k] != null and wanted.has(_slots[k])
		_levels[k] = move_toward(_levels[k], 1.0 if kept else 0.0, dt / LIGHT_FADE)
		if not kept and (jumped or _levels[k] <= 0.0):
			_slots[k] = null
			_levels[k] = 0.0
			for lamp in wanted:
				if not _slots.has(lamp):
					_slots[k] = lamp
					_levels[k] = 1.0 if jumped else 0.0
					break
		var lamp := _slots[k]
		var light := light_pool[k]
		light.visible = lamp != null
		if lamp == null:
			continue
		light.position = lamp.at
		light.omni_range = lamp.reach
		light.light_color = lamp.color if lamp.is_flame else lamp.color.lerp(PHOSPHOR, reveal)
		light.light_energy = lamp.energy * _levels[k] * _flicker(lamp)


func _pick_lamps() -> void:
	var near: Array[Vector2] = []
	for k in _lamps.size():
		if _is_awake(_lamps[k].home):
			near.append(Vector2(_lamps[k].at.distance_squared_to(_focus), k))
	near.sort()
	_wanted.clear()
	_wanted_heroes.clear()
	for pick in near:
		var lamp := _lamps[int(pick.y)]
		if lamp.is_hero and _wanted_heroes.size() < SHADOW_LIGHTS:
			_wanted_heroes.append(lamp)
		elif _wanted.size() < POOL_SIZE - SHADOW_LIGHTS:
			_wanted.append(lamp)


func _flicker(lamp: Lamp) -> float:
	if lamp.is_flame:
		return 0.92 + 0.05 * sin(_clock * 9.1 + lamp.phase) + 0.05 * sin(_clock * 5.3 + lamp.phase * 2.7)
	return 0.92 + 0.08 * sin(_clock * 1.6 + lamp.phase)


# Small life

func _build_ambience() -> void:
	var group := _group("Ambience", self)
	for kind: String in ["fireflies", "moths", "petals", "mist"]:
		_swarms[kind] = Swarm.new()
	_place_fireflies(_swarms.fireflies)
	_place_moths(_swarms.moths)
	_place_petals(_swarms.petals)
	_place_mist(_swarms.mist)
	_release(group, "Fireflies", _swarms.fireflies, Ambience._firefly_mesh(),
		Ambience._bug_paint(Color(1.3, 1.3, 1.3), true))
	_release(group, "Moths", _swarms.moths, Ambience._moth_mesh(), Ambience._bug_paint(Color(0.85, 0.85, 0.85)))
	_release(group, "Petals", _swarms.petals, Ambience._petal_mesh(), Ambience._bug_paint(Color(0.8, 0.8, 0.8)))
	_release(group, "Mist", _swarms.mist, Ambience._mist_mesh(), Ambience._mist_paint())


func _release(group: Node3D, title: String, swarm: Swarm, mesh: Mesh, paint: Material) -> void:
	mesh.surface_set_material(0, paint)
	swarm.buffer.resize(swarm.members.size() * 16)
	for k in swarm.members.size():
		swarm.members[k].slot = k * 16
		swarm.members[k].paint(swarm.buffer, swarm.members[k].color)
	var flock := MultiMesh.new()
	flock.transform_format = MultiMesh.TRANSFORM_3D
	flock.use_colors = true
	flock.mesh = mesh
	flock.custom_aabb = AABB(Vector3(-46.0, -9.0, -88.0), Vector3(132.0, 36.0, 134.0))
	flock.instance_count = swarm.members.size()
	swarm.node = MultiMeshInstance3D.new()
	swarm.node.name = title
	swarm.node.multimesh = flock
	swarm.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	group.add_child(swarm.node)


func _place_fireflies(swarm: Swarm) -> void:
	for id: String in FIREFLIES:
		var middle: Vector2 = Layout.get_region(id).center
		var reach: float = Layout.get_region(id).radius * 0.9
		for k in FIREFLIES[id]:
			var fly := Ambience.Firefly.new()
			var at := middle
			var wide := Vector2(_rng.randf_range(0.7, 1.6), _rng.randf_range(0.7, 1.6))
			var floor_y := 0.0
			for turn in 40:
				at = middle + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * reach * sqrt(_rng.randf())
				floor_y = -INF
				var bed := INF
				for i in 9:
					var way := Vector2.from_angle(i * TAU / 8.0) * float(i < 8)
					var p := at + way * wide
					var y := maxf(Layout.get_ground_height(p.x, p.y), Layout.get_water_height(p.x, p.y))
					floor_y = maxf(floor_y, y)
					bed = minf(bed, y)
				if floor_y - bed < 0.7 and Layout.edge_distance(at.x, at.y) > 3.5 and not _near_citadel(at, 1.8):
					break
			var lift := _rng.randf_range(0.2, 0.45)
			fly.home = Vector3(at.x, floor_y + 0.4 + lift + _rng.randf_range(0.0, 0.7), at.y)
			fly.sway = Vector3(wide.x, lift, wide.y)
			fly.color = Ambience.CYAN if _rng.randf() < 0.3 else Ambience.GOLD
			fly.size = _rng.randf_range(0.026, 0.034)
			fly.start = _rng.randf_range(0.0, TAU)
			fly.skew = _rng.randf_range(0.0, TAU)
			fly.across = 1.0 if _rng.randf() < 0.5 else 2.0
			fly.lift = 2.0 if _rng.randf() < 0.5 else 3.0
			var loop := Vector3(fly.sway.x, fly.sway.y * fly.lift, fly.sway.z * fly.across).length() / sqrt(2.0)
			fly.turn = _rng.randf_range(0.38, 0.68) / loop
			fly.beat = 1.0 / _rng.randf_range(2.6, 5.2)
			fly.lag = _rng.randf()
			fly.glow_share = _rng.randf_range(0.55, 0.65)
			swarm.members.append(fly)
			swarm.homes.append(id)


func _place_moths(swarm: Swarm) -> void:
	var flames := _lamps.filter(func(lamp: Lamp) -> bool: return lamp.is_flame)
	for k in MOTHS:
		# Spread them over the lamps of all regions.
		var lamp: Lamp = flames[(k * 7) % flames.size()]
		var moth := Ambience.Moth.new()
		moth.home = lamp.at + Vector3.UP * _rng.randf_range(-0.1, 0.35)
		moth.near = _rng.randf_range(0.35, 0.5)
		moth.far = _rng.randf_range(0.7, 1.1)
		moth.turn = _rng.randf_range(0.7, 1.25) / ((moth.near + moth.far) * 0.5) * (1.0 if _rng.randf() < 0.5 else -1.0)
		moth.stray = _rng.randf_range(1.3, 2.7)
		moth.start = _rng.randf_range(0.0, TAU)
		moth.flap = TAU * _rng.randf_range(12.0, 16.0)
		moth.size = _rng.randf_range(0.038, 0.048)
		moth.color = Ambience.MOTH_COLORS[k % 2]
		swarm.members.append(moth)
		swarm.homes.append(lamp.home)


## Petals come down from the great violet crowns.
func _place_petals(swarm: Swarm) -> void:
	var crowns: Array[Array] = []
	for id: String in DRESSING:
		for piece: Array in DRESSING[id]:
			if piece[0] == "tree_hero":
				crowns.append([id, Vector2(piece[1], piece[2]), piece[4]])
	for k in PETALS:
		var crown := crowns[k % crowns.size()]
		var away := sqrt(_rng.randf_range(1.0, 7.5)) * float(crown[2])
		var at: Vector2 = crown[1] + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * away
		var petal := Ambience.Petal.new()
		petal.swing = _rng.randf_range(0.2, 0.45)
		petal.home = Vector3(at.x, maxf(Layout.get_ground_height(at.x, at.y), Layout.get_water_height(at.x, at.y)), at.y)
		petal.pace = _rng.randf_range(0.07, 0.12)
		petal.lag = _rng.randf()
		petal.rock = _rng.randf_range(1.0, 1.9)
		petal.yaw = _rng.randf_range(0.0, TAU)
		petal.size = _rng.randf_range(0.055, 0.085)
		petal.color = Ambience.PETAL_COLORS[k % 2]
		swarm.members.append(petal)
		swarm.homes.append(crown[0])


## Low ribbons over the water, and more about the ankles in the damp hollows.
func _place_mist(swarm: Swarm) -> void:
	for k in MIST_WATER + MIST_LAND:
		var on_land := k >= MIST_WATER
		var wisp := Ambience.Wisp.new()
		wisp.half = Vector2(_rng.randf_range(1.2, 2.0), _rng.randf_range(0.45, 0.75))
		wisp.drift = _rng.randf_range(0.3, 0.8)
		wisp.turn = _rng.randf_range(0.1, 0.2)
		wisp.start = _rng.randf_range(0.0, TAU)
		wisp.color = Ambience.RIVER_MIST
		var found := false
		for turn in 400:
			var at := MIST_BEDS[k % MIST_BEDS.size()] + Vector2(_rng.randf_range(-6.0, 6.0), _rng.randf_range(-6.0, 6.0))
			var along := Vector2.from_angle(_rng.randf_range(0.0, TAU))
			if not on_land:
				var line := Layout.EAST_RIVER if k % 3 == 0 else Layout.SOUTH_RIVER
				if k % 6 == 1:
					line = Layout.UPPER_RIVER
				var bend := _rng.randi() % (line.size() - 2)
				var a := Vector2(line[bend].x, line[bend].y)
				var b := Vector2(line[bend + 1].x, line[bend + 1].y)
				along = (b - a).normalized()
				at = a.lerp(b, _rng.randf()) + along.orthogonal() * _rng.randf_range(-0.7, 0.7)
			var level := _surface(at)
			var clear := true
			for i: float in [-1.0, -0.5, 0.0, 0.5, 1.0]:
				for j: float in [-1.0, 0.0, 1.0]:
					var p := at + along * i * (wisp.half.x + wisp.drift) + along.orthogonal() * j * wisp.half.y
					clear = clear and absf(_surface(p) - level) < 0.12
			if not clear:
				continue
			wisp.home = Vector3(at.x, level + _rng.randf_range(0.18, 0.3), at.y)
			wisp.along = along
			found = true
			break
		if not found:
			push_error("no room for mist")
			continue
		swarm.members.append(wisp)
		swarm.homes.append(Layout.get_region_at(wisp.home.x, wisp.home.z).id if on_land else "")


func _surface(at: Vector2) -> float:
	return maxf(Layout.get_ground_height(at.x, at.y), Layout.get_water_height(at.x, at.y))


# Nodes

func _group(title: String, parent: Node3D) -> Node3D:
	var node := Node3D.new()
	node.name = title
	parent.add_child(node)
	return node


func _show(parent: Node3D, title: String, mesh: Mesh, paint: Material, casts: bool) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = paint
	if not casts:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	if parent == _terrain_base or parent == _water:
		_triangles += _triangles_in(mesh)
	return node


func _body(title: String, parent: Node3D) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = SOLID_LAYER
	body.collision_mask = 0
	parent.add_child(body)
	return body


func _collide(body: StaticBody3D, shape: Shape3D, at: Transform3D) -> void:
	var node := CollisionShape3D.new()
	node.shape = shape
	node.transform = at
	body.add_child(node)
	_colliders += 1
