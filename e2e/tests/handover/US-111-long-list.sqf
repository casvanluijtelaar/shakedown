// @check US-111 The owner is handed p1 behind a list of ten long items, hides it and opens the crate
// @tags US-111 US-112 MAN-02 handover
// @setups dedicated

// The owner's look of M23: run it with `shakedown run --setup dedicated handover/US-111-long-list`
// from the e2e folder; the session stays up until `shakedown session stop`.
// p1 stands away from the clients' start positions, with no first aid kit, and 9 m from the crate:
// there the crate is just below the middle of the screen, behind the list, whose ten items take
// two lines each. The person walks to it to come within the 3 m radius of its action Open crate.
private _crate = ["build the scene", {
    ["p1", AGLToASL [130, 130, 0], 0] call skd_fnc_place;
    ["p1", { player removeItems "FirstAidKit"; { _x == "FirstAidKit" } count items player }] call skd_fnc_on;
    ["skdfx_Crate", AGLToASL [130, 139, 0], 180] call skd_fnc_create
}] call skd_fnc_step;

["the crate and its action reached p1", {
    ["p1", {
        params ["_crate"];
        !isNull _crate
            && { (actionIDs _crate) findIf { ((_crate actionParams _x) select 0) isEqualTo "Open crate" } >= 0 }
    }, "the crate reached p1 with its action Open crate", 10, [_crate]] call skd_fnc_waitUntil;
}] call skd_fnc_step;

["p1", [
    "This list has ten items of two lines each, and it covers the ammo crate that stands in front of you.",
    "The title line of this list names Ctrl+Shift+H as the keys that hide it. Press them once to see the crate.",
    "With the list hidden, one line is left at the top of the screen. It names the ten items and the same keys.",
    "With the list hidden, the ammo crate stands on the ground 9 m in front of you, with nothing in between.",
    "With the list still hidden, walk to the crate and look around, just as you do when no list is up at all.",
    "Looking at the crate, the action menu (mouse wheel) offers Open crate while you stand within 3 m of it.",
    "You carry no first aid kit now. Opening the crate puts one in your inventory, which you see when you open it.",
    "Once the crate is open, the action menu no longer offers Open crate, however close to it you stand.",
    "Press Ctrl+Shift+H again and the whole list is back, in the same place and with the same ten items.",
    "Hold Ctrl+Shift+H for some seconds. The list changes once, at the press, and does not flicker while you hold."
]] call skd_fnc_handOver;
