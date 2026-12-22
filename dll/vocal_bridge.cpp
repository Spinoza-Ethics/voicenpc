// vocal_bridge_x64.dll: thin Arma 3 extension that forwards callExtension
// commands to the Python companion on 127.0.0.1 over WinHTTP.
//
// SQF usage:  "vocal_bridge" callExtension "config"
//             "vocal_bridge" callExtension "start|<id>|<unit name>"
//             "vocal_bridge" callExtension "stop|<id>|<unit name>|<relation>|<situation text>"
//             "vocal_bridge" callExtension "context|<id>|<unit name>|<relation>|<situation text>"
//             "vocal_bridge" callExtension "poll"
//
// The situation text may contain '|' (only the first four separators are
// structural), so the DLL forwards everything after the command unchanged.
//
// The companion port is read from the VN_PORT environment variable and
// defaults to 8765 (must match config.json).
//
// This file never throws across the extension boundary and never blocks for
// longer than the WinHTTP timeouts below, so a missing companion returns an
// error string instead of hanging or crashing Arma.

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <winhttp.h>

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <string>

#pragma comment(lib, "winhttp.lib")
#pragma comment(lib, "ws2_32.lib")

namespace {

constexpr INTERNET_PORT kDefaultPort = 8765;
constexpr DWORD kResolveMs = 500;
constexpr DWORD kConnectMs = 500;
constexpr DWORD kSendMs = 2000;
constexpr DWORD kReceiveMs = 3000;
constexpr DWORD kProbeMs = 50;        // longest wait for the port probe below
const char* const kUnreachable = "error|companion unreachable";
const char* const kBadCommand = "error|unknown command";
const char* const kVersion = "voicenpc bridge 0.2";

INTERNET_PORT ResolvePort() {
    wchar_t buf[16] = {};
    DWORD n = GetEnvironmentVariableW(L"VN_PORT", buf, 16);
    if (n == 0 || n >= 16) return kDefaultPort;
    long value = wcstol(buf, nullptr, 10);
    if (value < 1 || value > 65535) return kDefaultPort;
    return static_cast<INTERNET_PORT>(value);
}

// True if something accepts connections on the companion port.
// Why this exists: on some Windows setups a refused localhost connection takes about
// 2 s to report, and every callExtension runs on Arma's main thread, so a WinHTTP
// call to a closed companion froze the game. This probe is a non-blocking connect that
// waits at most kProbeMs. A live companion completes a loopback connect at once.
bool CompanionListening() {
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return true;  // cannot probe: let WinHTTP try

    bool listening = false;
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s != INVALID_SOCKET) {
        u_long nonBlocking = 1;
        ioctlsocket(s, FIONBIO, &nonBlocking);

        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_port = htons(ResolvePort());
        inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
        connect(s, reinterpret_cast<sockaddr*>(&addr), sizeof(addr));  // WSAEWOULDBLOCK is expected

        fd_set writable;
        FD_ZERO(&writable);
        FD_SET(s, &writable);
        timeval wait{0, static_cast<long>(kProbeMs * 1000)};
        if (select(0, nullptr, &writable, nullptr, &wait) == 1) {
            int err = 0;
            int len = sizeof(err);
            getsockopt(s, SOL_SOCKET, SO_ERROR, reinterpret_cast<char*>(&err), &len);
            listening = (err == 0);
        }
        closesocket(s);
    }
    WSACleanup();
    return listening;
}

// Copies text into Arma's output buffer, always NUL-terminated.
void CopyOut(char* output, int outputSize, const std::string& text) {
    if (!output || outputSize <= 0) return;
    size_t cap = static_cast<size_t>(outputSize) - 1;
    size_t n = std::min(cap, text.size());
    std::memcpy(output, text.data(), n);
    output[n] = '\0';
}

struct Handle {
    HINTERNET h = nullptr;
    Handle() = default;
    explicit Handle(HINTERNET x) : h(x) {}
    ~Handle() { if (h) WinHttpCloseHandle(h); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    explicit operator bool() const { return h != nullptr; }
};

// POSTs payload to http://127.0.0.1:<port>/<route> and returns the body.
// Returns kUnreachable on any transport failure.
std::string Forward(const std::string& route, const std::string& payload) {
    if (!CompanionListening()) return kUnreachable;

    Handle session(WinHttpOpen(L"voicenpc/0.1", WINHTTP_ACCESS_TYPE_NO_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0));
    if (!session) return kUnreachable;
    WinHttpSetTimeouts(session.h, kResolveMs, kConnectMs, kSendMs, kReceiveMs);

    Handle connect(WinHttpConnect(session.h, L"127.0.0.1", ResolvePort(), 0));
    if (!connect) return kUnreachable;

    std::wstring path(route.begin(), route.end());
    path.insert(path.begin(), L'/');
    const bool isGet = (route == "health");
    Handle request(WinHttpOpenRequest(connect.h, isGet ? L"GET" : L"POST", path.c_str(),
                                      nullptr, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, 0));
    if (!request) return kUnreachable;

    const wchar_t* headers = L"Content-Type: text/plain; charset=utf-8";
    BOOL sent = WinHttpSendRequest(request.h, isGet ? WINHTTP_NO_ADDITIONAL_HEADERS : headers,
                                   isGet ? 0 : static_cast<DWORD>(-1L),
                                   isGet ? WINHTTP_NO_REQUEST_DATA : const_cast<char*>(payload.data()),
                                   isGet ? 0 : static_cast<DWORD>(payload.size()),
                                   isGet ? 0 : static_cast<DWORD>(payload.size()), 0);
    if (!sent || !WinHttpReceiveResponse(request.h, nullptr)) return kUnreachable;

    std::string body;
    for (;;) {
        DWORD available = 0;
        if (!WinHttpQueryDataAvailable(request.h, &available)) return kUnreachable;
        if (available == 0) break;
        std::string chunk(available, '\0');
        DWORD read = 0;
        if (!WinHttpReadData(request.h, &chunk[0], available, &read)) return kUnreachable;
        body.append(chunk.data(), read);
        if (body.size() > 65536) break;  // companion replies are tiny; guard anyway
    }
    return body;
}

// Splits "cmd|rest" at the first '|'.
void Split(const std::string& input, std::string& cmd, std::string& rest) {
    size_t bar = input.find('|');
    if (bar == std::string::npos) {
        cmd = input;
        rest.clear();
    } else {
        cmd = input.substr(0, bar);
        rest = input.substr(bar + 1);
    }
}

std::string Dispatch(const std::string& function) {
    std::string cmd, rest;
    Split(function, cmd, rest);
    if (cmd == "start" || cmd == "stop" || cmd == "context" || cmd == "poll" || cmd == "config") {
        std::string body = Forward(cmd, rest);
        return body.empty() ? std::string("error|empty companion reply") : body;
    }
    if (cmd == "health") return Forward("health", "");
    return kBadCommand;
}

}  // namespace

extern "C" {

__declspec(dllexport) void __stdcall RVExtensionVersion(char* output, int outputSize,
                                                         const char* /*function*/) {
    CopyOut(output, outputSize, kVersion);
}

__declspec(dllexport) void __stdcall RVExtension(char* output, int outputSize,
                                                  const char* function) {
    try {
        CopyOut(output, outputSize, Dispatch(function ? function : ""));
    } catch (...) {
        CopyOut(output, outputSize, "error|bridge internal error");
    }
}

}  // extern "C"
