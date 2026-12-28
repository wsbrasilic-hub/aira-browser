/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. https://mozilla.org/MPL/2.0/
 * Local startup lock, not disk encryption or protection from a Windows user
 * who can read/modify their own profile and Credential Manager. The installer
 * requires enrollment. Nothing is sent off the machine.
 */
#include "AiraAccess.h"
#include <windows.h>
#include <wincred.h>
#include <bcrypt.h>
#include <shlobj.h>
#include <cwchar>
#include <cstdlib>
#include <cstring>
#include <string>

namespace aira {
constexpr wchar_t kTitle[] = L"\u00C1ira Browser - WS Brasil IC";
constexpr wchar_t kOwner[] = L"WSBrasilIC/Aira/Access/v1/owner";
constexpr wchar_t kPrefix[] = L"WSBrasilIC/Aira/Access/v1/user/";
constexpr ULONGLONG kRounds = 600000;
constexpr DWORD kMagic = 0x41524131;
constexpr size_t kMaxName = 40, kMinPassword = 12, kMaxPassword = 128;
struct Record {
  DWORD magic;
  wchar_t name[kMaxName + 1];
  BYTE salt[16];
  BYTE hash[32];
  BYTE profile[16]; // Random ID, never chosen by user and never reused.
};
static_assert(sizeof(wchar_t) == 2, "Windows UTF-16 required");

struct Input {
  wchar_t user[CREDUI_MAX_USERNAME_LENGTH+1]{};
  wchar_t pass[CREDUI_MAX_PASSWORD_LENGTH+1]{};
  ~Input() { SecureZeroMemory(pass, sizeof(pass)); }
};

enum class Read { Missing, Valid, Error };
static void Notice(const wchar_t* message, UINT flags = MB_ICONINFORMATION) {
  MessageBoxW(nullptr, message, kTitle, MB_OK | flags | MB_SETFOREGROUND);
}
static bool SafeName(const wchar_t* name) {
  size_t n = wcslen(name);
  if (n < 3 || n > kMaxName) return false;
  for (size_t i=0; i<n; ++i) {
    wchar_t c = name[i];
    if (!((c >= L'a' && c <= L'z') || (c >= L'A' && c <= L'Z') ||
          (c >= L'0' && c <= L'9') || c == L'_' || c == L'-' || c == L'.')) return false;
  }
  return true;
}
static std::wstring UserTarget(const wchar_t* name) {
  std::wstring out(kPrefix);
  for (; *name; ++name) out += (*name >= L'A' && *name <= L'Z') ? *name+32 : *name;
  return out;
}
static bool Hash(const wchar_t* password, const BYTE* salt, BYTE* digest) {
  size_t len=wcslen(password);
  if (len < kMinPassword || len > kMaxPassword) return false;
  BCRYPT_ALG_HANDLE alg=nullptr;
  if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr,
      BCRYPT_ALG_HANDLE_HMAC_FLAG) < 0) return false;
  NTSTATUS rc=BCryptDeriveKeyPBKDF2(alg,
      reinterpret_cast<PUCHAR>(const_cast<wchar_t*>(password)), static_cast<ULONG>(len*sizeof(wchar_t)),
      const_cast<PUCHAR>(salt), 16, kRounds, digest, 32, 0);
  BCryptCloseAlgorithmProvider(alg, 0);
  return rc >= 0;
}
static bool Equal(const BYTE* a, const BYTE* b, size_t n) {
  BYTE diff=0;
  for (size_t i=0;i<n;++i) diff |= a[i]^b[i];
  return diff == 0;
}
static bool Verify(const Record& r, const Input& i) {
  if (_wcsicmp(r.name, i.user) != 0) return false;
  BYTE actual[32]{};
  bool ok=Hash(i.pass, r.salt, actual) && Equal(actual,r.hash,sizeof(actual));
  SecureZeroMemory(actual,sizeof(actual));
  return ok;
}
static bool CreateRecord(const Input& i, Record& r, bool owner, const Record* previous=nullptr) {
  if (!SafeName(i.user)) return false;
  ZeroMemory(&r,sizeof(r));r.magic=kMagic;
  wcscpy_s(r.name, i.user);
  if (previous) memcpy(r.profile,previous->profile,sizeof(r.profile));
  else if (!owner && BCryptGenRandom(nullptr,r.profile,sizeof(r.profile),BCRYPT_USE_SYSTEM_PREFERRED_RNG)<0) return false;
  return BCryptGenRandom(nullptr,r.salt,sizeof(r.salt),BCRYPT_USE_SYSTEM_PREFERRED_RNG)>=0 && Hash(i.pass,r.salt,r.hash);
}
static Read ReadRecord(const wchar_t* target, Record& r) {
  PCREDENTIALW stored=nullptr;
  if (!CredReadW(target,CRED_TYPE_GENERIC,0,&stored))
    return GetLastError()==ERROR_NOT_FOUND ? Read::Missing : Read::Error;
  bool ok=stored->CredentialBlobSize==sizeof(r) && stored->CredentialBlob;
  if (ok) {
    memcpy(&r,stored->CredentialBlob,sizeof(r));
    ok=r.magic==kMagic && r.name[kMaxName]==0 && SafeName(r.name);
  }
  CredFree(stored);
  return ok ? Read::Valid : Read::Error;
}
static bool WriteRecord(const wchar_t* target, Record& r) {
  CREDENTIALW cred{};
  cred.Type=CRED_TYPE_GENERIC;
  cred.TargetName=const_cast<wchar_t*>(target);
  cred.UserName=r.name;
  cred.CredentialBlobSize=sizeof(r);
  cred.CredentialBlob=reinterpret_cast<LPBYTE>(&r);
  cred.Persist=CRED_PERSIST_LOCAL_MACHINE; // Per Windows user, not shared between accounts.
  return CredWriteW(&cred,0)!=FALSE;
}
static bool Prompt(const wchar_t* message, Input& i) {
  CREDUI_INFOW info{};info.cbSize=sizeof(info);info.pszCaptionText=kTitle;info.pszMessageText=message;
  BOOL save=FALSE;
  DWORD result=CredUIPromptForCredentialsW(&info,L"WSBrasilIC/Aira",nullptr,0,
      i.user,_countof(i.user),i.pass,_countof(i.pass),&save,
      CREDUI_FLAGS_GENERIC_CREDENTIALS|CREDUI_FLAGS_ALWAYS_SHOW_UI|
      CREDUI_FLAGS_DO_NOT_PERSIST|CREDUI_FLAGS_EXCLUDE_CERTIFICATES);
  if (result!=NO_ERROR) return false;
  return true;
}
static bool Enroll(Record& out, bool owner, const Record* existing, const Record* root) {
  Input next,confirm;
  if (existing) wcscpy_s(next.user,existing->name);
  if (!Prompt(L"Crie o acesso local. Usu\u00E1rio: 3 a 40 caracteres (letras, n\u00FAmeros, ponto, h\u00EDfen). Senha: 12 a 128 caracteres.",next)) return false;
  if (!SafeName(next.user) || wcslen(next.pass)<kMinPassword || wcslen(next.pass)>kMaxPassword ||
      (existing && _wcsicmp(existing->name,next.user)!=0) || (!owner && root && _wcsicmp(root->name,next.user)==0)) {
    Notice(L"Usu\u00E1rio ou senha fora das regras. Em troca de senha, mantenha o usu\u00E1rio.", MB_ICONWARNING);return false;
  }
  if (!owner && !existing) {
    Record old{};auto found=ReadRecord(UserTarget(next.user).c_str(),old);
    if (found!=Read::Missing) { Notice(L"Usu\u00E1rio j\u00E1 existente ou indispon\u00EDvel.", MB_ICONWARNING);return false; }
  }
  wcscpy_s(confirm.user,next.user);
  if (!Prompt(L"Confirme o mesmo usu\u00E1rio e senha.",confirm)) return false;
  if (_wcsicmp(next.user,confirm.user)!=0 || wcscmp(next.pass,confirm.pass)!=0) {
    Notice(L"A confirma\u00E7\u00E3o n\u00E3o confere.",MB_ICONWARNING);return false;
  }
  return CreateRecord(next,out,owner,existing) && WriteRecord(owner?kOwner:UserTarget(out.name).c_str(),out);
}
static bool ResetEmployee(const Record& owner) {
  Input replacement,confirm;
  if (!Prompt(L"Informe o usu\u00E1rio do colaborador existente e uma NOVA senha (12 a 128 caracteres).", replacement)) return false;
  if (!SafeName(replacement.user) || _wcsicmp(owner.name,replacement.user)==0 ||
      wcslen(replacement.pass)<kMinPassword || wcslen(replacement.pass)>kMaxPassword) return false;
  Record prior{},next{};
  auto target=UserTarget(replacement.user);
  if (ReadRecord(target.c_str(),prior)!=Read::Valid) return false;
  wcscpy_s(confirm.user,replacement.user);
  if (!Prompt(L"Confirme o mesmo usu\u00E1rio e a nova senha.",confirm) ||
      _wcsicmp(replacement.user,confirm.user)!=0 || wcscmp(replacement.pass,confirm.pass)!=0) return false;
  return CreateRecord(replacement,next,false,&prior) && WriteRecord(target.c_str(),next);
}
static bool Authenticate(const Record& owner, bool ownerOnly, Record& selected, bool& isOwner) {
  for (unsigned attempt=0;attempt<3;++attempt) {
    Input i;
    if (!Prompt(L"Informe seu usu\u00E1rio e senha para abrir o \u00C1ira. O acesso fica neste computador.",i)) return false;
    isOwner=SafeName(i.user) && _wcsicmp(owner.name,i.user)==0;
    bool found=isOwner;
    if (isOwner) selected=owner;
    else if (!ownerOnly && SafeName(i.user)) found=ReadRecord(UserTarget(i.user).c_str(),selected)==Read::Valid;
    if (found && Verify(selected,i)) return true;
    Sleep(1200*(attempt+1));
    Notice(L"Acesso negado. Verifique suas credenciais.",MB_ICONWARNING);
  }
  return false;
}
// Keep a session identity marker alive in the browser parent. The auth mutex
// serializes writes. A different employee must exit the prior browser first;
// same-account re-launches may forward URLs to the same Gecko profile.
// Same-Windows-account attackers are outside this local convenience boundary.
struct ActiveSession { DWORD magic; BYTE profile[16]; };
static HANDLE activeSessionHandle=nullptr;
static bool EnterSession(const Record& profile) {
  HANDLE h=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(ActiveSession),L"Local\\WSBrasilIC.Aira.ActiveSession.v1");
  if (!h) return false;
  bool existed=GetLastError()==ERROR_ALREADY_EXISTS;
  auto* view=static_cast<ActiveSession*>(MapViewOfFile(h,FILE_MAP_ALL_ACCESS,0,0,sizeof(ActiveSession)));
  if (!view) {CloseHandle(h);return false;}
  bool ok=true;
  if (existed) ok=view->magic==kMagic && Equal(view->profile,profile.profile,sizeof(profile.profile));
  else { view->magic=kMagic;memcpy(view->profile,profile.profile,sizeof(profile.profile)); }
  UnmapViewOfFile(view);
  if (!ok) {CloseHandle(h);return false;}
  activeSessionHandle=h; // Kernel closes the handle at process exit; no password in mapping.
  return true;
}
static bool EnsureDir(const std::wstring& path) {
  if (!CreateDirectoryW(path.c_str(),nullptr) && GetLastError()!=ERROR_ALREADY_EXISTS) return false;
  DWORD attr=GetFileAttributesW(path.c_str());
  return attr!=INVALID_FILE_ATTRIBUTES && (attr&FILE_ATTRIBUTE_DIRECTORY) && !(attr&FILE_ATTRIBUTE_REPARSE_POINT);
}
static bool SetEmployeeProfile(const Record& r) {
  PWSTR local=nullptr;
  if (FAILED(SHGetKnownFolderPath(FOLDERID_LocalAppData,0,nullptr,&local))) return false;
  std::wstring path(local);CoTaskMemFree(local);
  path += L"\\AiraAccessProfiles";
  if (!EnsureDir(path)) return false;
  path += L"\\";
  static constexpr wchar_t hex[]=L"0123456789abcdef";
  for (BYTE b:r.profile) {path+=hex[b>>4];path+=hex[b&15];}
  if (!EnsureDir(path)) return false;
  // Gecko keys remoting by the full profile path. Both roots are isolated
  // for normal access; no process count or sandbox flags are changed.
  return SetEnvironmentVariableW(L"XRE_PROFILE_PATH",path.c_str()) &&
         SetEnvironmentVariableW(L"XRE_PROFILE_LOCAL_PATH",path.c_str());
}
static bool Flag(const char* arg,const char* name) {
  if (*arg=='-' || *arg=='/') { ++arg; if(*arg=='-')++arg; return _stricmp(arg,name)==0; }
  return false;
}
static bool IsURL(const char* s) { return _strnicmp(s,"https://",8)==0 || _strnicmp(s,"http://",7)==0; }
static bool EmployeeArguments(int argc,char** argv) {
  if (argc==1) return true;
  if (argc==2) return IsURL(argv[1]) || Flag(argv[1],"first-startup") || Flag(argv[1],"os-restarted");
  if (argc==3) return (Flag(argv[1],"url") || Flag(argv[1],"private-window") || Flag(argv[1],"new-window")) && IsURL(argv[2]);
  if (argc==4) return Flag(argv[1],"osint") && Flag(argv[2],"url") && IsURL(argv[3]);
  return false;
}
static bool InstalledMarker(bool& required) {
  wchar_t exe[32768]{};
  DWORD n=GetModuleFileNameW(nullptr,exe,_countof(exe));
  if (!n || n>=_countof(exe)) return false;
  wchar_t* slash=wcsrchr(exe,L'\\');if(!slash) return false;
  std::wstring marker(exe,slash-exe+1);marker+=L"aira-access-required";
  DWORD flags=GetFileAttributesW(marker.c_str());
  if(flags!=INVALID_FILE_ATTRIBUTES) { required=true;return true; }
  DWORD error=GetLastError();required=false;
  return error==ERROR_FILE_NOT_FOUND || error==ERROR_PATH_NOT_FOUND;
}
}

// -1 continues Gecko; any other value stops before Gecko/XPCOM/profile load.
int AiraAccessBeforeBrowser(int argc,char** argv) {
  using namespace aira;
  bool required=false;
  if (!InstalledMarker(required)) { Notice(L"N\u00E3o foi poss\u00EDvel verificar a instala\u00E7\u00E3o.",MB_ICONERROR);return 1; }
  bool create=argc==2 && Flag(argv[1],"aira-configurar-acesso");
  bool add=argc==2 && Flag(argv[1],"aira-adicionar-usuario");
  bool change=argc==2 && Flag(argv[1],"aira-alterar-senha");
  bool reset=argc==2 && Flag(argv[1],"aira-redefinir-usuario");
  Record owner{}, selected{};
  Read found=ReadRecord(kOwner,owner);
  if (!required && found==Read::Missing && !create && !add && !change && !reset) return -1;
  // Serialize setup/auth prompts per interactive Windows session, not browser processes.
  HANDLE mutex=CreateMutexW(nullptr,FALSE,L"Local\\WSBrasilIC.Aira.AccessPrompt.v1");
  if (!mutex) return 1;
  DWORD wait=WaitForSingleObject(mutex,0);
  if (wait!=WAIT_OBJECT_0 && wait!=WAIT_ABANDONED) { CloseHandle(mutex);return 1; }
  struct Guard { HANDLE h; ~Guard(){ReleaseMutex(h);CloseHandle(h);} } guard{mutex};
  found=ReadRecord(kOwner,owner);
  if(found==Read::Error) { Notice(L"Acesso local indispon\u00EDvel. Procure o administrador.",MB_ICONERROR);return 1; }
  bool isOwner=true;
  if (found==Read::Missing) {
    if (add || change || reset) { Notice(L"Configure primeiro o acesso administrador.");return 1; }
    if (!Enroll(owner,true,nullptr,nullptr)) return 1;
    Notice(L"Acesso administrador configurado. Guarde sua senha em local seguro.");
    selected=owner;
  } else {
    if (!Authenticate(owner,add||reset||create,selected,isOwner)) return 1;
    if (add) {
      Record worker{};if (!Enroll(worker,false,nullptr,&owner)) return 1;
      Notice(L"Usu\u00E1rio cadastrado. O colaborador ter\u00E1 um perfil novo, sem os atalhos e sess\u00F5es do administrador.");return 0;
    }
    if (reset) {
      if (!ResetEmployee(owner)) { Notice(L"N\u00E3o foi poss\u00EDvel redefinir a senha. Confira o usu\u00E1rio e a confirma\u00E7\u00E3o.",MB_ICONWARNING);return 1; }
      Notice(L"Senha do colaborador redefinida. O perfil foi mantido.");return 0;
    }
    if(change) {
      Record replacement{};if(!Enroll(replacement,isOwner,&selected,&owner)) return 1;
      Notice(L"Senha alterada.");return 0;
    }
  }
  if (create) return 0;
  if (!EnterSession(selected)) {
    Notice(L"Outro perfil do \u00C1ira est\u00E1 aberto. Use Sair e bloquear antes de trocar de usu\u00E1rio.",MB_ICONWARNING);return 1;
  }
  if (!isOwner) {
    if (GetEnvironmentVariableW(L"XUL_APP_FILE",nullptr,0) || !EmployeeArguments(argc,argv) || !SetEmployeeProfile(selected)) {
      Notice(L"N\u00E3o foi poss\u00EDvel abrir o perfil do colaborador. Use o atalho normal do \u00C1ira.",MB_ICONERROR);return 1;
    }
    // Prevent inherited alternate profile-selection/reset paths from selecting
    // an unrelated profile. This is convenience isolation, not Windows ACLs.
    SetEnvironmentVariableW(L"XRE_RESTARTED_BY_PROFILE_MANAGER",nullptr);
    SetEnvironmentVariableW(L"SELECTABLE_PROFILE_RESET_PATH",nullptr);
    SetEnvironmentVariableW(L"SELECTABLE_PROFILE_RESET_STORE_ID",nullptr);
    SetEnvironmentVariableW(L"MOZ_RESET_PROFILE_RESTART",nullptr);
  }
  return -1;
}
