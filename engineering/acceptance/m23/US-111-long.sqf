// @check US-111 MAN-02 a check builds a scene around the fixture's crate and hands p1 over with ten things to look for of two lines each
// @tags US-111 acceptance
// @setups ded sp

private _crate = ["build the scene", {
    ["p1", AGLToASL [150, 150, 0], 0] call skd_fnc_place;
    ["skdfx_Crate", AGLToASL [150, 152, 0], 180] call skd_fnc_create
}] call skd_fnc_step;

["p1 sees the crate", {
    ["p1", { !isNull (_this select 0) }, "the crate reached p1", 10, [_crate]] call skd_fnc_waitUntil;
}] call skd_fnc_step;

["p1", [
    "Item one: an ammo crate stands two metres in front of you, on the ground and level with it.",
    "Item two: looking at the crate, the action menu on the mouse wheel offers the entry Open crate.",
    "Item three: choosing Open crate puts one more first aid kit in your inventory, and only one.",
    "Item four: once the crate is open, the action menu offers the entry Open crate no more at all.",
    "Item five: walk around the crate, and it stays where it stands without shaking or sinking.",
    "Item six: step back ten metres from the crate, and its shape and colours stay the same as near.",
    "Item seven: crouch beside the crate, and your soldier's hands and weapon do not go through it.",
    "Item eight: look at the sky above the crate, and no smoke, light or other effect hangs over it.",
    "Item nine: listen while you stand beside the crate, and no sound of it repeats or cuts off.",
    "Item ten: look at the second player's soldier, who stands far away from you and does not move."
]] call skd_fnc_handOver;
