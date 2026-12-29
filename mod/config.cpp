class CfgPatches
{
    class voicenpc
    {
        units[] = {};
        weapons[] = {};
        requiredVersion = 2.00;
        requiredAddons[] = {"A3_Functions_F"};
        author = "voicenpc MVP";
        authors[] = {"voicenpc MVP"};
    };
};

class CfgFunctions
{
    class VN
    {
        tag = "VN";

        class Core
        {
            file = "voicenpc\functions";
            class init
            {
                postInit = 1;
            };
            class pttStart {};
            class pttStop {};
            class pttWatch {};
            class pollReply {};
            class unitName {};
            class notifyError {};
            class relation {};
            class dirText {};
            class buildContext {};
            class syncConfig {};
            class command {};
            class mark {};
            class clearMark {};
            class markPos {};
            class markAi {};
            class markShare {};
            class markReceive {};
            class markName {};
            class vehicleKind {};
            class objectFamily {};
            class hasMark {};
            class chatLine {};
            class toast {};
            class drawMarks {};
            class drawContextDots {};
            class contextArea {};
            class lookMarked {};
            class equip {};
        };
    };
};

class CfgRemoteExec
{
    // Only the functions named here may be run on this machine by remoteExec (voice mark sharing).
    class Functions
    {
        mode = 1;
        jip = 0;
        class VN_fnc_markReceive
        {
            allowedTargets = 0;
            jip = 0;
        };
    };
};
