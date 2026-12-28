// Disposable Windows test harness for the same native implementation.
// No interactive production passwords, and no test bypass in the browser.
#include "../native/AiraAccess.cpp"
#include <cstdio>
#include <cstdlib>
#define CHECK(expr) do { if(!(expr)) { std::fprintf(stderr,"FAIL %s:%d %s\n",__FILE__,__LINE__,#expr); return 1; } } while(0)
int main() {
  using namespace aira;
  Input admin, other;
  wcscpy_s(admin.user,L"test-admin");wcscpy_s(admin.pass,L"Test-only password 284!");
  wcscpy_s(other.user,L"test-worker");wcscpy_s(other.pass,L"Test-only password 641!");
  Record root{},worker{},second{},replacement{};
  CHECK(!SafeName(L"../unsafe"));CHECK(SafeName(L"staff.1"));
  CHECK(CreateRecord(admin,root,true));CHECK(Verify(root,admin));CHECK(!Verify(root,other));
  CHECK(CreateRecord(other,worker,false));CHECK(CreateRecord(other,second,false));
  CHECK(!Equal(worker.salt,second.salt,sizeof(worker.salt)));
  CHECK(!Equal(worker.profile,second.profile,sizeof(worker.profile)));
  CHECK(Verify(worker,other));
  wcscpy_s(other.pass,L"Changed test password 514!");
  CHECK(!Verify(worker,other));CHECK(CreateRecord(other,replacement,false,&worker));
  CHECK(Equal(worker.profile,replacement.profile,sizeof(worker.profile)));CHECK(Verify(replacement,other));
  CHECK(!Equal(worker.hash,replacement.hash,sizeof(worker.hash)));
  std::wstring target=L"WSBrasilIC/Aira/CI/"+std::to_wstring(GetCurrentProcessId())+L"-"+std::to_wstring(GetTickCount64());
  Record found{};
  CHECK(ReadRecord(target.c_str(),found)==Read::Missing);
  CHECK(WriteRecord(target.c_str(),replacement));
  bool readOk=ReadRecord(target.c_str(),found)==Read::Valid;
  // remove fixture even if the readback fails.
  CHECK(CredDeleteW(target.c_str(),CRED_TYPE_GENERIC,0));
  CHECK(readOk);CHECK(Verify(found,other));CHECK(ReadRecord(target.c_str(),found)==Read::Missing);
  char a0[]="aira.exe", a1[]="-profile", a2[]="C:\\other", a3[]="-osint", a4[]="-url", a5[]="https://example.com";
  char* prohibited[]={a0,a1,a2};char* allowed[]={a0,a3,a4,a5};
  CHECK(!EmployeeArguments(3,prohibited));CHECK(EmployeeArguments(4,allowed));
  // Shared-session lock is tested on the ephemeral CI Windows desktop only.
  CHECK(EnterSession(root));CHECK(!EnterSession(worker));
  CloseHandle(activeSessionHandle);activeSessionHandle=nullptr;
  CHECK(EnterSession(worker));CloseHandle(activeSessionHandle);activeSessionHandle=nullptr;
  std::puts("OK: local credential hashing, rejects wrong credentials, per-user profile IDs, password reset, Credential Manager and active-profile gate.");
  return 0;
}
