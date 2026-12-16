// @check US-099 CFG-03 the mod whose folder one of the project's files names is loaded on every machine
// @tags US-099 acceptance
// @setups sp ded

["every machine has cba_main", {
    ["all", { isClass (configFile >> "CfgPatches" >> "cba_main") }, "==", true, "cba_main is loaded"] call skd_fnc_expectEach;
}] call skd_fnc_step;
