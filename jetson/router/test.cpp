#include "route.hpp"
#include <iostream>
#include <stdexcept>

int main() {
    using qwen4_route::request_edit;
    int tests = 0;
    auto check = [&](bool edits, const common_json & body) {
        if (request_edit(body) != edits) throw std::runtime_error(body.dump());
        ++tests;
    };
    for (const auto * text : {"Update my class", "Please improve it", "Refactor", "REFACTOR!", "modify that",
         "Could you fix this please?", "Rewrite this to create a new connection", "Optimise this function",
         "Optimize the attached source", "Make it faster", "Add logging to this", "Please clean up that code",
         "```python\n# create a list\nxs = []\n```\nImprove this code.", "Edit this Python module."}) {
        check(true, {{"prompt", text}});
    }
    for (const auto * text : {"Create a new module", "Write a function to update users", "Build a refactor tool",
         "Explain how to improve it", "Do not change this", "Don't update the source", "Updates in December",
         "What is an edit?", "Describe `update`", "~~~python\n# refactor\n~~~", "updated_value", "", "Hi",
         "Implement a function that will remove duplicates"}) {
        check(false, {{"prompt", text}});
    }
    check(true, common_json::parse(R"({"messages":[{"role":"user","content":"create something"},{"role":"assistant","content":"OK"},{"role":"user","content":[{"type":"text","text":"Please refactor this"}]}]})"));
    check(false, common_json::parse(R"({"messages":[{"role":"system","content":"update"},{"role":"user","content":"fix this"},{"role":"assistant","content":"improve"},{"role":"user","content":"Create a new one"}]})"));
    check(false, common_json::parse(R"({"messages":[],"prompt":"update"})"));
    check(true, {{"prompt","create"},{"qwen4_mode","edits"}});
    check(false, {{"prompt","refactor"},{"qwen4_mode","coding"}});
    std::cout << tests << " routing tests passed\n";
}
