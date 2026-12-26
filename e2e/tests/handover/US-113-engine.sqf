// @check US-113 The owner is handed p2 100 m from a truck whose engine runs beside p1, and listens
// @tags US-113 MAN-03 handover
// @setups dedicated

// The owner's listen of M24: run it with
// `shakedown run --setup dedicated --sound p2 handover/US-113-engine` from the e2e folder; the
// session stays up until `shakedown session stop`.
// p1 stands 6 m from the truck, where the engine is loud, and p2 100 m from it, facing it.
private _truck = ["build the scene", {
    ["p1", AGLToASL [136, 130, 0], 270] call skd_fnc_place;
    ["p2", AGLToASL [130, 230, 0], 180] call skd_fnc_place;
    private _t = ["B_Truck_01_transport_F", AGLToASL [130, 130, 0], 0] call skd_fnc_create;
    ["server", { (_this select 0) engineOn true }, [_t]] call skd_fnc_on;
    _t
}] call skd_fnc_step;

["p2 sees the truck 100 m away with its engine on", {
    ["p2", {
        params ["_truck"];
        !isNull _truck && { isEngineOn _truck } && { abs ((player distance _truck) - 100) < 5 }
    }, "the truck reached p2 with its engine on, 100 m away", 10, [_truck]] call skd_fnc_waitUntil;
}, [_truck]] call skd_fnc_step;

["p2", [
    "A truck stands 100 m in front of you with its engine running. p1 stands right beside it.",
    "From here you hear the engine faintly or not at all, not as loud as it is where p1 stands.",
    "Walk to the truck: the engine grows louder. Walk away again: it fades.",
    "Click another program's window: you still hear this game."
]] call skd_fnc_handOver;
