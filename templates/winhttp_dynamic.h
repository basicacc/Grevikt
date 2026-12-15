/* winhttp_dynamic.h — load winhttp.dll at runtime to avoid static import of WINHTTP.dll
 * Include this AFTER <winhttp.h> inside any Windows-only translation unit.
 * Each TU gets its own static copy of the function pointers (loaded on first call). */
#ifndef WINHTTP_DYNAMIC_H
#define WINHTTP_DYNAMIC_H

#ifdef _WIN32
#include <windows.h>

typedef HINTERNET (WINAPI *_wh_fn_Open)(LPCWSTR, DWORD, LPCWSTR, LPCWSTR, DWORD);
typedef HINTERNET (WINAPI *_wh_fn_Connect)(HINTERNET, LPCWSTR, INTERNET_PORT, DWORD);
typedef HINTERNET (WINAPI *_wh_fn_OpenRequest)(HINTERNET, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR*, DWORD);
typedef BOOL      (WINAPI *_wh_fn_CloseHandle)(HINTERNET);
typedef BOOL      (WINAPI *_wh_fn_SendRequest)(HINTERNET, LPCWSTR, DWORD, LPVOID, DWORD, DWORD, DWORD_PTR);
typedef BOOL      (WINAPI *_wh_fn_ReceiveResponse)(HINTERNET, LPVOID);
typedef BOOL      (WINAPI *_wh_fn_QueryDataAvailable)(HINTERNET, LPDWORD);
typedef BOOL      (WINAPI *_wh_fn_ReadData)(HINTERNET, LPVOID, DWORD, LPDWORD);
typedef BOOL      (WINAPI *_wh_fn_SetOption)(HINTERNET, DWORD, LPVOID, DWORD);
typedef BOOL      (WINAPI *_wh_fn_AddRequestHeaders)(HINTERNET, LPCWSTR, DWORD, DWORD);
typedef BOOL      (WINAPI *_wh_fn_CrackUrl)(LPCWSTR, DWORD, DWORD, LPURL_COMPONENTS);
typedef BOOL      (WINAPI *_wh_fn_QueryHeaders)(HINTERNET, DWORD, LPCWSTR, LPVOID, LPDWORD, LPDWORD);

static HMODULE         _g_hWinHttp             = NULL;
static _wh_fn_Open     _p_wh_Open              = NULL;
static _wh_fn_Connect  _p_wh_Connect           = NULL;
static _wh_fn_OpenRequest _p_wh_OpenRequest    = NULL;
static _wh_fn_CloseHandle _p_wh_CloseHandle    = NULL;
static _wh_fn_SendRequest _p_wh_SendRequest    = NULL;
static _wh_fn_ReceiveResponse _p_wh_RecvResp   = NULL;
static _wh_fn_QueryDataAvailable _p_wh_QDA     = NULL;
static _wh_fn_ReadData _p_wh_ReadData          = NULL;
static _wh_fn_SetOption _p_wh_SetOpt           = NULL;
static _wh_fn_AddRequestHeaders _p_wh_AddHdrs  = NULL;
static _wh_fn_CrackUrl _p_wh_CrackUrl          = NULL;
static _wh_fn_QueryHeaders _p_wh_QueryHdrs     = NULL;

static void _wh_load(void) {
    if (_g_hWinHttp) return;
    _g_hWinHttp = LoadLibraryA("winhttp.dll");
    if (!_g_hWinHttp) return;
    _p_wh_Open       = (_wh_fn_Open)        GetProcAddress(_g_hWinHttp, "WinHttpOpen");
    _p_wh_Connect    = (_wh_fn_Connect)     GetProcAddress(_g_hWinHttp, "WinHttpConnect");
    _p_wh_OpenRequest= (_wh_fn_OpenRequest) GetProcAddress(_g_hWinHttp, "WinHttpOpenRequest");
    _p_wh_CloseHandle= (_wh_fn_CloseHandle) GetProcAddress(_g_hWinHttp, "WinHttpCloseHandle");
    _p_wh_SendRequest= (_wh_fn_SendRequest) GetProcAddress(_g_hWinHttp, "WinHttpSendRequest");
    _p_wh_RecvResp   = (_wh_fn_ReceiveResponse) GetProcAddress(_g_hWinHttp, "WinHttpReceiveResponse");
    _p_wh_QDA        = (_wh_fn_QueryDataAvailable) GetProcAddress(_g_hWinHttp, "WinHttpQueryDataAvailable");
    _p_wh_ReadData   = (_wh_fn_ReadData)    GetProcAddress(_g_hWinHttp, "WinHttpReadData");
    _p_wh_SetOpt     = (_wh_fn_SetOption)   GetProcAddress(_g_hWinHttp, "WinHttpSetOption");
    _p_wh_AddHdrs    = (_wh_fn_AddRequestHeaders) GetProcAddress(_g_hWinHttp, "WinHttpAddRequestHeaders");
    _p_wh_CrackUrl   = (_wh_fn_CrackUrl)   GetProcAddress(_g_hWinHttp, "WinHttpCrackUrl");
    _p_wh_QueryHdrs  = (_wh_fn_QueryHeaders) GetProcAddress(_g_hWinHttp, "WinHttpQueryHeaders");
}

#undef WinHttpOpen
#undef WinHttpConnect
#undef WinHttpOpenRequest
#undef WinHttpCloseHandle
#undef WinHttpSendRequest
#undef WinHttpReceiveResponse
#undef WinHttpQueryDataAvailable
#undef WinHttpReadData
#undef WinHttpSetOption
#undef WinHttpAddRequestHeaders
#undef WinHttpCrackUrl
#undef WinHttpQueryHeaders

#define WinHttpOpen(a,b,c,d,e)            (_wh_load(), _p_wh_Open       ? _p_wh_Open(a,b,c,d,e)       : NULL)
#define WinHttpConnect(a,b,c,d)           (_wh_load(), _p_wh_Connect    ? _p_wh_Connect(a,b,c,d)       : NULL)
#define WinHttpOpenRequest(a,b,c,d,e,f,g) (_wh_load(), _p_wh_OpenRequest? _p_wh_OpenRequest(a,b,c,d,e,f,g) : NULL)
#define WinHttpCloseHandle(a)             (_wh_load(), _p_wh_CloseHandle ? _p_wh_CloseHandle(a)         : FALSE)
#define WinHttpSendRequest(a,b,c,d,e,f,g) (_wh_load(), _p_wh_SendRequest? _p_wh_SendRequest(a,b,c,d,e,f,g) : FALSE)
#define WinHttpReceiveResponse(a,b)       (_wh_load(), _p_wh_RecvResp   ? _p_wh_RecvResp(a,b)          : FALSE)
#define WinHttpQueryDataAvailable(a,b)    (_wh_load(), _p_wh_QDA        ? _p_wh_QDA(a,b)               : FALSE)
#define WinHttpReadData(a,b,c,d)          (_wh_load(), _p_wh_ReadData   ? _p_wh_ReadData(a,b,c,d)       : FALSE)
#define WinHttpSetOption(a,b,c,d)         (_wh_load(), _p_wh_SetOpt     ? _p_wh_SetOpt(a,b,c,d)        : FALSE)
#define WinHttpAddRequestHeaders(a,b,c,d) (_wh_load(), _p_wh_AddHdrs   ? _p_wh_AddHdrs(a,b,c,d)       : FALSE)
#define WinHttpCrackUrl(a,b,c,d)          (_wh_load(), _p_wh_CrackUrl  ? _p_wh_CrackUrl(a,b,c,d)      : FALSE)
#define WinHttpQueryHeaders(a,b,c,d,e,f)  (_wh_load(), _p_wh_QueryHdrs ? _p_wh_QueryHdrs(a,b,c,d,e,f)  : FALSE)

#endif /* _WIN32 */
#endif /* WINHTTP_DYNAMIC_H */
