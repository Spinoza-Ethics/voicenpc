/*
    VN_fnc_objectFamily
    Params: [object]. Returns the family word for a non-vehicle object:
    Rock, Tree, Bush, Wall, Fence, Barrel, Crate, Building (a building or a house), else Object.
    The terrain base classes are matched with isKindOf, which is unverified in game
    (AgentDirectory section 7, item 10). A miss falls back to "Object", which is a safe failure.
*/

params ["_obj"];

if (_obj isKindOf "Rock") exitWith { "Rock" };
if (_obj isKindOf "Tree") exitWith { "Tree" };
if (_obj isKindOf "Bush") exitWith { "Bush" };
if (_obj isKindOf "Wall") exitWith { "Wall" };
if (_obj isKindOf "Fence") exitWith { "Fence" };
if (_obj isKindOf "Barrel") exitWith { "Barrel" };
if (_obj isKindOf "Crate") exitWith { "Crate" };
// Terrain houses from nearestTerrainObjects are "House"; both count as buildings.
if (_obj isKindOf "Building" || {_obj isKindOf "House"}) exitWith { "Building" };
"Object"
