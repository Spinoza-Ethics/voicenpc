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
            class pollReply {};
            class findTarget {};
            class unitName {};
            class notifyError {};
            class relation {};
            class dirText {};
            class buildContext {};
            class syncConfig {};
            class command {};
            class mark {};
            class markPos {};
            class markAi {};
            class markName {};
            class hasMark {};
            class chatLine {};
            class drawMarks {};
            class lookMarked {};
        };
    };
};
