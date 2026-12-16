// @check US-099 CFG-03 the dedicated session keeps the world of shakedown.toml
// @tags US-099 acceptance
// @setups ded

["every machine is on Stratis", {
    ["all", { worldName }, "==", "Stratis", "the world is Stratis"] call skd_fnc_expectEach;
}] call skd_fnc_step;
