#pragma once
#include <algorithm>
#include <string>
#include "json.h"
#include "actions.hpp"

namespace qwen4_route {

// Scan natural language only. This is a hint for speculative execution.
// Neither tokenization nor the model input is changed.
inline bool wants_edit(const std::string & text) {
    std::string words = " ";
    bool fenced = false, inline_code = false;
    char marker = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        const char c = text[i];
        if ((c == '`' || c == '~') && i + 2 < text.size() &&
                text[i+1] == c && text[i+2] == c && (!fenced || marker == c)) {
            fenced = !fenced;
            marker = c;
            inline_code = false;
            i += 2;
        } else if (fenced) {
            continue;
        } else if (c == '`') {
            inline_code = !inline_code;
        } else if (inline_code && c != '\n') {
            continue;
        } else if (c >= 'A' && c <= 'Z') {
            words += char(c + ('a' - 'A'));
            continue;
        } else if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_') {
            words += c;
            continue;
        }
        if (c == '\n') inline_code = false;
        if (words.back() != ' ') words += ' ';
    }
    words += ' ';
    size_t edit = std::string::npos, create = std::string::npos;
    for (const auto & key : edit_actions) edit = std::min(edit, words.find(key));
    for (const auto & key : new_actions) create = std::min(create, words.find(key));
    if (edit == std::string::npos) return false;
    // Handle "don't refactor, create..." and "do not change ...".
    for (const std::string neg : {" not", " don t", " never", " without"}) {
        if (edit >= neg.size() && words.compare(edit-neg.size(),neg.size(),neg) == 0) return false;
    }
    if (create < edit) {
        // "Write a function to update ..." is new work.
        return false;
    }
    if (words.compare(edit, 5, " add ") == 0 && words.find(" to ", edit) == std::string::npos &&
        words.find(" this ", edit) == std::string::npos && words.find(" existing ", edit) == std::string::npos &&
        words.find(" above ", edit) == std::string::npos && words.find(" it ", edit) == std::string::npos &&
        words.find(" here ", edit) == std::string::npos) return false;
    return true;
}

inline bool request_edit(const common_json & data) {
    if (data.contains("qwen4_mode")) {
        if (data.at("qwen4_mode") == "edits") return true;
        if (data.at("qwen4_mode") == "coding") return false;
    }
    if (data.contains("messages") && data.at("messages").is_array()) {
        const auto & msgs = data.at("messages");
        for (size_t n = msgs.size(); n > 0; --n) {
            const auto & msg = msgs.at(n-1);
            if (!msg.contains("role") || msg.at("role") != "user") continue;
            if (!msg.contains("content")) return false;
            const auto & content = msg.at("content");
            if (content.is_string()) return wants_edit(content.get<std::string>());
            std::string text;
            if (content.is_array()) {
                for (const auto & part : content) {
                    if (part.contains("type") && (part.at("type") == "text" || part.at("type") == "input_text")
                            && part.contains("text") && part.at("text").is_string()) {
                        text += part.at("text").get<std::string>();
                        text += '\n';
                    }
                }
            }
            return wants_edit(text);
        }
        return false;
    }
    return data.contains("prompt") && data.at("prompt").is_string() &&
        wants_edit(data.at("prompt").get<std::string>());
}
} // namespace qwen4_route
