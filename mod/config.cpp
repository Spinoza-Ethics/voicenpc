class CfgPatches
{
    class VocalNpc
    {
        units[] = {};
        weapons[] = {};
        requiredVersion = 2.00;
        requiredAddons[] = {"A3_Functions_F"};
        author = "Vocal NPC MVP";
        authors[] = {"Vocal NPC MVP"};
    };
};

class CfgFunctions
{
    class VN
    {
        tag = "VN";

        class Core
        {
            file = "vocal_npc\functions";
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
        };
    };
};
