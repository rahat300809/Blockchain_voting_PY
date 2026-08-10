#define main original_main
#include "core.cpp"
#undef main

int main(int argc, char* argv[])
{
    Blockchain bc(argc, argv);
    bc.load_blockchain();

    polling_agent_panel(bc);

    return 0;
}