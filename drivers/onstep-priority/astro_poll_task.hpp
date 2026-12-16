// Astroberry cooperative polling task. No threads and no serial I/O here.
#pragma once
#include <coroutine>
#include <utility>

template <typename T> class AstroPollTask
{
public:
    struct promise_type
    {
        T value{};
        bool failed = false;
        AstroPollTask get_return_object()
        { return AstroPollTask{std::coroutine_handle<promise_type>::from_promise(*this)}; }
        std::suspend_always initial_suspend() noexcept { return {}; }
        std::suspend_always final_suspend() noexcept { return {}; }
        std::suspend_always yield_value(int) noexcept { return {}; }
        void return_value(T result) noexcept { value = result; }
        void unhandled_exception() noexcept { failed = true; }
    };
    AstroPollTask() = default;
    AstroPollTask(const AstroPollTask &) = delete;
    AstroPollTask &operator=(const AstroPollTask &) = delete;
    AstroPollTask(AstroPollTask &&other) noexcept : handle(std::exchange(other.handle, {})) {}
    AstroPollTask &operator=(AstroPollTask &&other) noexcept
    {
        if (this != &other)
        {
            if (handle) handle.destroy();
            handle = std::exchange(other.handle, {});
        }
        return *this;
    }
    ~AstroPollTask() { if (handle) handle.destroy(); }
    explicit operator bool() const noexcept { return bool(handle); }
    bool next()
    {
        if (!handle || handle.done()) return false;
        handle.resume();
        return !handle.done();
    }
    T result() const { return handle.promise().value; }
    bool failed() const { return handle.promise().failed; }
private:
    explicit AstroPollTask(std::coroutine_handle<promise_type> value) : handle(value) {}
    std::coroutine_handle<promise_type> handle{};
};
