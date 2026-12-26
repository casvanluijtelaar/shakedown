// @check US-113 MAN-03 p1 stands beside a truck whose engine runs and p2, 60 m away, is handed over to listen
// @tags US-113 acceptance
// @setups ded

["build the scene", {
    ["p1", AGLToASL [150, 150, 0], 0] call skd_fnc_place;
    ["p2", AGLToASL [150, 90, 0], 0] call skd_fnc_place;
    private _truck = ["B_Truck_01_transport_F", AGLToASL [150, 158, 0], 90] call skd_fnc_create;
    ["server", { (_this select 0) engineOn true; true }, [_truck]] call skd_fnc_on;
}] call skd_fnc_step;

["p2", [
    "A truck stands about 60 m in front of you with its engine running.",
    "Walk to it: the engine grows louder."
]] call skd_fnc_handOver;
