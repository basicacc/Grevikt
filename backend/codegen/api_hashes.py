def _djb2(name: str) -> int:
    h = 5381
    for c in name:
        h = ((h << 5) + h + ord(c)) & 0xFFFFFFFF
    return h


def compute_api_hashes() -> dict:
    modules = [
        "kernel32.dll",
        "ntdll.dll",
        "user32.dll",
        "advapi32.dll",
        "ws2_32.dll",
        "gdi32.dll",
        "winmm.dll",
        "netapi32.dll",
        "iphlpapi.dll",
        "crypt32.dll",
        "shell32.dll",
        "ole32.dll",
        "oleaut32.dll",
        "bcrypt.dll",
        "secur32.dll",
        "winhttp.dll",
        "wininet.dll",
        "wldap32.dll",
    ]

    functions = [
        # ── kernel32 ─────────────────────────────────────────────────────────
        "CloseHandle", "CreateFileA", "CreateFileMappingA", "CreateProcessA",
        "CreateRemoteThread", "CreateThread", "CreateWaitableTimerA", "ExitProcess",
        "FlushInstructionCache", "FreeConsole", "FreeLibrary", "GetComputerNameA",
        "GetCurrentProcess", "GetLastError", "GetModuleHandleA", "GetProcAddress",
        "GetProcessHeap", "GetSystemInfo", "GetTickCount64", "GlobalMemoryStatusEx",
        "HeapAlloc", "HeapFree", "IsDebuggerPresent", "LoadLibraryA",
        "MapViewOfFile", "OpenProcess", "ReadFile", "SetWaitableTimer", "Sleep",
        "UnmapViewOfFile", "VirtualAlloc", "VirtualAllocEx", "VirtualFree",
        "VirtualProtect", "WaitForSingleObject", "WriteFile", "WriteProcessMemory",
        # kernel32 additions
        "AddVectoredExceptionHandler", "ConnectNamedPipe", "CopyFileA",
        "CreateDirectoryA", "CreateEventA", "CreateEventW", "CreateMutexA",
        "CreateNamedPipeA", "CreatePipe", "CreateProcessW", "CreateTimerQueueTimer",
        "CreateToolhelp32Snapshot", "DeleteFileA", "DeleteFileW",
        "DeleteTimerQueueTimer", "DisconnectNamedPipe", "DuplicateHandle",
        "ExpandEnvironmentStringsA", "FileTimeToSystemTime", "FindClose",
        "FindFirstFileA", "FindNextFileA", "FlushFileBuffers", "GetCommandLineA",
        "GetCurrentDirectoryA", "GetCurrentProcessId", "GetCurrentThread",
        "GetCurrentThreadId", "GetDriveTypeA", "GetEnvironmentVariableA",
        "GetExitCodeProcess", "GetExitCodeThread", "GetFileAttributesA",
        "GetFileAttributesExA", "GetFileSize", "GetFileSizeEx", "GetFileTime",
        "GetFullPathNameA", "GetLogicalDrives", "GetModuleFileNameA",
        "GetOverlappedResult", "GetStdHandle", "GetSystemDirectoryA",
        "GetSystemDirectoryW", "GetSystemTimeAsFileTime", "GetTempPathA",
        "GetTempPathW", "GetThreadContext", "GetTickCount", "GetWindowsDirectoryA",
        "GlobalAlloc", "GlobalLock", "GlobalSize", "GlobalUnlock",
        "LocalFileTimeToFileTime", "LocalFree", "Module32First", "Module32Next",
        "MultiByteToWideChar", "OpenEventA", "OpenMutexA", "OpenThread",
        "PeekNamedPipe", "Process32First", "Process32Next",
        "QueryFullProcessImageNameA", "QueryPerformanceCounter",
        "QueryPerformanceFrequency", "ReadProcessMemory", "ReleaseMutex",
        "RemoveDirectoryA", "ResumeThread", "SetCurrentDirectoryA",
        "SetDllDirectoryA", "SetEndOfFile", "SetEvent", "SetFileAttributesA",
        "SetFilePointer", "SetFileTime", "SetHandleInformation",
        "SetNamedPipeHandleState", "SetThreadContext", "SuspendThread",
        "SystemTimeToFileTime", "TerminateProcess", "TerminateThread",
        "Thread32First", "Thread32Next", "VirtualFreeEx", "VirtualProtectEx",
        "WaitNamedPipeA", "WideCharToMultiByte",

        # ── user32 ───────────────────────────────────────────────────────────
        "FindWindowA",
        "CallNextHookEx", "CloseClipboard", "DestroyWindow", "DispatchMessageA",
        "EmptyClipboard", "GetAsyncKeyState", "GetClipboardData",
        "GetClipboardSequenceNumber", "GetDC", "GetDesktopWindow",
        "GetForegroundWindow", "GetKeyboardLayout", "GetKeyState",
        "GetSystemMetrics", "GetWindowTextW", "GetWindowThreadProcessId",
        "OpenClipboard", "PeekMessageA", "ReleaseDC", "SendInput", "SendMessageA",
        "SetClipboardData", "SetWindowsHookExA", "ToUnicodeEx", "TranslateMessage",
        "UnhookWindowsHookEx",

        # ── advapi32 ─────────────────────────────────────────────────────────
        "GetUserNameA",
        "AdjustTokenPrivileges", "AllocateAndInitializeSid", "ChangeServiceConfig2A",
        "ChangeServiceConfigA", "CheckTokenMembership", "CloseServiceHandle",
        "ControlService", "CreateProcessAsUserA", "CreateProcessWithTokenW",
        "CreateServiceA", "CryptAcquireContextA", "CryptGenRandom",
        "CryptReleaseContext", "CryptUnprotectData", "DeleteService",
        "DuplicateTokenEx", "FreeSid", "GetTokenInformation",
        "ImpersonateLoggedOnUser", "LogonUserA", "LookupAccountSidA",
        "LookupPrivilegeNameA", "LookupPrivilegeValueA", "OpenProcessToken",
        "OpenSCManagerA", "OpenServiceA", "QueryServiceStatusEx", "RegCloseKey",
        "RegConnectRegistryA", "RegCreateKeyExA", "RegDeleteKeyA", "RegDeleteTreeA",
        "RegDeleteValueA", "RegEnumKeyA", "RegEnumKeyExA", "RegEnumValueA",
        "RegLoadKeyA", "RegOpenKeyExA", "RegQueryInfoKeyA", "RegQueryValueExA",
        "RegQueryValueExW", "RegSaveKeyA", "RegSetValueExA", "RegUnLoadKeyA",
        "RevertToSelf", "StartServiceA",

        # ── ws2_32 ───────────────────────────────────────────────────────────
        "WSAStartup",
        "WSACleanup", "WSAGetLastError", "accept", "bind", "closesocket",
        "connect", "freeaddrinfo", "getaddrinfo", "gethostbyname", "getsockopt",
        "inet_addr", "inet_ntoa", "ioctlsocket", "listen", "recv", "recvfrom",
        "select", "send", "sendto", "setsockopt", "socket",

        # ── ntdll ────────────────────────────────────────────────────────────
        "NtCreateFile", "NtCreateProcessEx", "NtCreateSection", "NtCreateThreadEx",
        "NtProtectVirtualMemory", "NtQueryDirectoryFile", "NtQueryInformationProcess",
        "NtQuerySystemInformation", "NtQueueApcThread", "NtSetInformationFile",
        "NtUnmapViewOfSection", "NtWriteVirtualMemory", "RtlAddFunctionTable",
        "RtlCaptureContext", "RtlCreateProcessParametersEx", "RtlInitUnicodeString",

        # ── gdi32 ────────────────────────────────────────────────────────────
        "BitBlt", "CreateCompatibleBitmap", "CreateCompatibleDC", "DeleteDC",
        "DeleteObject", "GetDIBits", "GetObjectA", "SelectObject",
        "SetStretchBltMode", "StretchBlt",

        # ── winmm ────────────────────────────────────────────────────────────
        "waveInAddBuffer", "waveInClose", "waveInOpen", "waveInPrepareHeader",
        "waveInReset", "waveInStart", "waveInStop", "waveInUnprepareHeader",

        # ── netapi32 ─────────────────────────────────────────────────────────
        "DsGetDcNameA", "NetApiBufferFree", "NetGetJoinInformation",
        "NetLocalGroupAddMembers", "NetSessionEnum", "NetShareEnum", "NetUserAdd",
        "NetUserModalsGet", "NetWkstaUserEnum",

        # ── iphlpapi ─────────────────────────────────────────────────────────
        "GetAdaptersInfo", "GetIpAddrTable", "GetIpNetTable", "GetTcpTable",
        "SendARP",

        # ── crypt32 ──────────────────────────────────────────────────────────
        "CertAddCertificateContextToStore", "CertCloseStore",
        "CertEnumCertificatesInStore", "CertGetEnhancedKeyUsage", "CertNameToStrA",
        "CertOpenStore", "CertOpenSystemStoreA", "CryptAcquireCertificatePrivateKey",
        "CryptBinaryToStringA", "CryptStringToBinaryA", "PFXExportCertStoreEx",

        # ── shell32 ──────────────────────────────────────────────────────────
        "DragQueryFileA", "ShellExecuteExA", "SHGetFolderPathA",

        # ── ole32 ────────────────────────────────────────────────────────────
        "CLSIDFromString", "CoCreateInstance", "CoGetObject", "CoInitialize",
        "CoInitializeEx", "CoSetProxyBlanket", "CoUninitialize",
        "CreateStreamOnHGlobal",

        # ── oleaut32 ─────────────────────────────────────────────────────────
        "SafeArrayAccessData", "SafeArrayCreate", "SafeArrayDestroy",
        "SafeArrayGetElement", "SafeArrayGetLBound", "SafeArrayGetUBound",
        "SafeArrayPutElement", "SafeArrayUnaccessData", "SysAllocString",
        "SysFreeString", "VariantClear", "VariantInit",

        # ── bcrypt ───────────────────────────────────────────────────────────
        "BCryptCloseAlgorithmProvider", "BCryptCreateHash", "BCryptDecrypt",
        "BCryptDestroyHash", "BCryptDestroyKey", "BCryptEncrypt", "BCryptExportKey",
        "BCryptFinalizeKeyPair", "BCryptFinishHash", "BCryptGenerateKeyPair",
        "BCryptGenerateSymmetricKey", "BCryptGenRandom", "BCryptHashData",
        "BCryptOpenAlgorithmProvider", "BCryptSetProperty",

        # ── secur32 ──────────────────────────────────────────────────────────
        "AcquireCredentialsHandleA", "DeleteSecurityContext", "FreeContextBuffer",
        "FreeCredentialsHandle", "InitializeSecurityContextA",
        "LsaCallAuthenticationPackage", "LsaConnectUntrusted",
        "LsaDeregisterLogonProcess", "LsaFreeReturnBuffer",
        "LsaLookupAuthenticationPackage",

        # ── winhttp ──────────────────────────────────────────────────────────
        "WinHttpAddRequestHeaders", "WinHttpCloseHandle", "WinHttpConnect",
        "WinHttpCrackUrl", "WinHttpOpen", "WinHttpOpenRequest",
        "WinHttpQueryDataAvailable", "WinHttpQueryHeaders", "WinHttpReadData",
        "WinHttpReceiveResponse", "WinHttpSendRequest", "WinHttpSetOption",

        # ── wininet ──────────────────────────────────────────────────────────
        "HttpQueryInfoA", "HttpSendRequestA", "InternetReadFile", "InternetWriteFile",

        # ── wldap32 ──────────────────────────────────────────────────────────
        "ldap_add_sA", "ldap_bind_sA", "ldap_count_entries", "ldap_first_entry",
        "ldap_get_dnA", "ldap_get_valuesA", "ldap_get_values_lenA", "ldap_initA",
        "ldap_memfreeA", "ldap_modify_sA", "ldap_msgfree", "ldap_next_entry",
        "ldap_search_sA", "ldap_set_option", "ldap_simple_bind_sA", "ldap_unbind",
        "ldap_value_freeA", "ldap_value_free_len",
    ]

    return {
        "modules":   {m: f"0x{_djb2(m):08x}" for m in modules},
        "functions": {f: f"0x{_djb2(f):08x}" for f in functions},
    }
