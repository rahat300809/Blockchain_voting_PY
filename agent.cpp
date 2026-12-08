#define main original_main
#include "core.cpp"
#undef main

int main(int argc, char* argv[])
{
    Blockchain bc(argc, argv);
    bc.load_blockchain();

    if(bc.is_daemon_requested(argc, argv))
    {
        bc.run_daemon_forever();
        return 0;
    }

    polling_agent_panel(bc);
    return 0;
}
