// No INDI, Bluetooth or motors. Compile this with a native C++20 compiler.
#include "../drivers/onstep-priority/astro_poll_task.hpp"
#include <cassert>
#include <stdexcept>
#include <vector>
#include <iostream>

AstroPollTask<bool> queries(std::vector<int> &events, int &destroyed)
{
    struct Guard { int &count; ~Guard() { ++count; } } guard{destroyed};
    for (int i = 1; i <= 20; ++i)
    {
        co_yield 0;
        events.push_back(i); // represents one COMPLETE serial transaction
    }
    co_return true;
}

AstroPollTask<bool> parent(std::vector<int> &events, int &destroyed)
{
    auto child = queries(events, destroyed);
    while (child.next()) co_yield 0;
    if (child.failed()) co_return false;
    co_return child.result();
}

AstroPollTask<bool> fails()
{
    co_yield 0;
    throw std::runtime_error("fixture");
    co_return false;
}

int main()
{
    std::vector<int> events;int destroyed=0;
    auto task=parent(events,destroyed);
    while (true)
    {
        const auto before=events.size();const bool more=task.next();
        assert(events.size()-before<=1); // return to the event loop between transactions
        if (!more) break;
    }
    assert(task.result()&&!task.failed()&&events.size()==20&&destroyed==1);
    events.clear();auto interrupted=parent(events,destroyed);
    while (events.size()<2) interrupted.next();
    interrupted={}; // equivalent to command priority cancelling a suspended poll
    events.push_back(100); // movement/STOP can now run before query number 3
    assert(events.size()==3&&events.back()==100&&destroyed==2);
    auto failure=fails();while(failure.next()){}assert(failure.failed());
    std::cout << "PASS cooperative task: one transaction per step, nested task, cancellation/destruction, exception; NO hardware\n";
}
