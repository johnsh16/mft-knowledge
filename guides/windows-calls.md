# Windows calls: what a file transfer asks of the operating system

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> A file transfer server never touches a disk or a network card itself. It asks Windows, one small request at a time: open this file, write these bytes, rename it, accept that connection. Most odd transfer faults are the answer to one of those requests.
>
> - **MFT:** “The file is in use”, half-copied files and jobs that miss a file all start here. The numbers Windows returns, such as 5 and 32, tell you whether to fix a permission or simply wait.
> - **IBM i:** The calls are Windows only, but the problems are not. IBM i [locks objects](https://www.ibm.com/support/pages/lock-enforcement-rules) in the same spirit, and reports [`CPFA030`, object already in use](https://www.ibm.com/support/pages/how-determine-what-job-locking-file-message-cpfa030-rc1-object-already-use). Its files can also appear as a Windows share through [IBM i NetServer](https://www.ibm.com/support/pages/netserver-best-practices), and then every rule for network shares applies.
> - **Db2:** Db2 locks single records as well as whole tables, much like locks on part of a file. Export a busy table to a file and transfer the file.
> - **DataPower:** DataPower is not a Windows system and makes none of these calls. Its file pollers use the same trick as a safe upload, though: they [rename a file to claim it](https://www.ibm.com/docs/en/SS9H2Y_10.6.x/commands/sftppollerhandlercommands.html).

![Windows share modes match IBM i lock states. Windows error 32 matches message CPFA030. Resource Monitor matches the WRKOBJLCK command. Your own retry matches the WAITFILE and WAITRCD settings on a file.](images/windows-calls-ibmi.png)

*Locking on Windows and IBM i, side by side*

## What an OS call is

A program runs in its own space and cannot reach hardware or other programs directly. To do anything outside that space it calls a function that Windows provides. These functions are known as the **Windows API**, or Win32.

![A transfer program calls the Windows API, which passes requests to the kernel. The kernel uses the file system, the network file client or TCP/IP to reach a local disk, a file share or a client.](images/windows-calls-layers.png)

*Where a call goes*

Managed file transfer (MFT) uses a small part of the API. Four groups cover nearly everything:

| Group | Typical calls | What they are for |
| --- | --- | --- |
| Files | `CreateFile`, `ReadFile`, `WriteFile`, `CloseHandle` | The contents of a file |
| Names | `MoveFileEx`, `DeleteFile`, `FindFirstFile`, `ReadDirectoryChangesW` | Renaming, deleting, listing and watching |
| Network | `accept`, `recv`, `send` and faster versions of them | Connections to clients |
| Identity | `LogonUser`, `ImpersonateLoggedOnUser` | Whose permissions apply |

Many of these names end in `W` in Microsoft’s documentation, such as `CreateFileW`. That is the version that takes Unicode names. The older `A` version uses a legacy code page, which can damage names with accents.

### Two habits of every call

**Handles.** Opening a file, a connection or a login returns a [handle](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files), a number that stands for the open thing. Every later call quotes the handle, and closing it ends the program’s claim. Much of this guide comes down to who still has a handle open.

**Error codes.** A call that fails leaves a number, which the program reads with `GetLastError`. Error 32 is always “in use by another process”, whichever program reports it. The number is more useful than the program’s own wording, so look for it in the log.

## Opening a file

`CreateFile` opens files as well as creating them. It is the most important call in file transfer, because it is where most refusals happen. The program states three things.

**What it wants to do**: read, write or delete. Windows checks this against the file’s permissions.

**What to do if the file exists, or does not:**

| Choice | File exists | File does not exist |
| --- | --- | --- |
| `CREATE_NEW` | Fails, error 80 | Creates it |
| `CREATE_ALWAYS` | Empties it | Creates it |
| `OPEN_EXISTING` | Opens it | Fails, error 2 |
| `OPEN_ALWAYS` | Opens it, contents kept | Creates it |
| `TRUNCATE_EXISTING` | Empties it | Fails, error 2 |

An overwriting upload normally means `CREATE_ALWAYS`. The old contents go at the moment of opening, before the first new byte arrives. `CREATE_NEW` is the safe choice when nothing may be overwritten, because the check and the creation are a single step.

**What others may do at the same time.** This is the share mode, and it needs its own section.

## Share modes, and “the file is in use”

Every open states which kinds of access it will tolerate from other programs: reading, writing, deleting, any mix of them, or none. Deleting includes renaming.

When a second program opens the file, Windows [compares both sides](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files):

1. Does the first program’s share mode allow what the second wants to do?
2. Does the second program’s share mode allow what the first is already doing?

If either answer is no, the open fails with error 32, a sharing violation. The second question is the one people miss.

![An upload holds a file open for writing and shares reading. A reader that shares only reading is refused with error 32. A reader that shares reading and writing gets in, and sees an incomplete file. If the upload shares nothing, both readers are refused.](images/windows-calls-sharing.png)

*Three ways to open a file that is still being uploaded*

The middle case explains two everyday puzzles:

- **One program can read a file and another cannot.** The first tolerates other writers and the second does not. Neither is broken.
- **A job picks up half a file with no error.** The job tolerated writers and the uploader tolerated readers, so Windows had no reason to refuse.

For a transfer, error 32 is the better result. It says clearly that the file is not ready, and a job can wait and try again. A successful read of an incomplete file says nothing.

### Share modes are not permissions

Error 32 and error 5 are often confused:

| Code | Name | Meaning | Remedy |
| --- | --- | --- | --- |
| 5 | Access denied | This account may not do this | Usually permissions |
| 32 | Sharing violation | Someone has it open in a way that conflicts | Wait, or find who holds it |

Waiting rarely fixes error 5, and changing permissions never fixes error 32.

Backup agents, virus scanners and people with a file open in Excel can all hold handles. A scanner may open a new file just as it is finished, which is when an MFT job wants to rename it. A short retry deals with this better than any setting.

### Locks on part of a file

A program can also lock a range of bytes with [`LockFileEx`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfileex). The open succeeds, and a later read or write of that range fails with error 33. Databases often do this. A transfer that opens a file and then fails part way through with 33 has probably met one.

## Writing, and when data is safe

`WriteFile` hands bytes to Windows, and normally returns before they reach the disk. They sit in memory, in the [system file cache](https://learn.microsoft.com/en-us/windows/win32/fileio/file-caching), and Windows writes them out in the background. This makes small writes fast. It also gives “written” three meanings. [`FlushFileBuffers`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers) is the call that asks for the last one.

![After WriteFile succeeds, the data survives a program crash but may be incomplete, and a power cut may lose it. After CloseHandle succeeds it survives a crash, but a power cut may still lose it. After FlushFileBuffers succeeds it survives both, if the disk honours the request.](images/windows-calls-safe.png)

*What each success protects against*

Closing a file does not force it to disk. That matters in one case: a server confirms an upload, the client deletes its copy, and the power fails seconds later. A program that needs certainty flushes before it confirms, or opens the file with `FILE_FLAG_WRITE_THROUGH`. Flushing after every write is slow, so it belongs once, at the end.

### A safe upload, call by call

![The program creates report.csv.part, writes blocks, flushes, closes, and renames it to report.csv. The final name does not exist until the last step.](images/windows-calls-upload.png)

*The calls behind an upload under a temporary name*

This is the Windows side of the “upload, then rename” habit in [the SFTP guide](sftp.md) and [the FTP guide](ftp-rfc959.md). Until the last call, no job looking for `report.csv` can find it. If the connection drops, what remains is plainly marked as unfinished.

Every step can fail, and every result matters. A full disk may show up as error 112 on any write.

## Renaming, moving, copying and deleting

### Rename and move

Renaming and moving are the same call, [`MoveFileEx`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw). What it does depends on whether both names are on the same volume, which usually means the same drive letter or share.

![On the same volume, a move changes only the name, so it is quick at any size. Between volumes, Windows copies the data and then deletes the original, so a partial file can be seen under the final name.](images/windows-calls-move.png)

*One call, two very different operations*

| | Same volume | Different volume |
| --- | --- | --- |
| Work done | The name changes, no data moves | Full copy, then delete |
| Time | About the same at any size | Grows with the file |
| Final name visible early | No | Yes, while the copy runs |
| If interrupted | Old name or new name | Possibly a partial copy, with the original intact |
| Permissions | [Kept from the old folder](https://learn.microsoft.com/en-us/troubleshoot/windows-client/windows-security/permissions-on-copying-moving-files) | Taken from the new folder |

Three consequences for MFT:

- **Keep the staging folder on the same volume as the final folder.** Otherwise the rename that was meant to make a file appear whole becomes a slow, visible copy.
- **Check permissions after a move.** A file moved within a volume keeps the permissions of the staging folder. The next user may be refused in a folder where every other file works.
- **Read “succeeded” with care.** In a move between volumes, if the copy works and the delete does not, the call still succeeds and leaves the original behind. A job that scans that folder will find the file again.

By default the call fails if the new name exists. A program must ask to replace it, and must also ask before Windows will turn a move into a copy. Without that second permission, a move between volumes fails with error 17.

Microsoft’s page does not promise that a rename within a volume is a single indivisible step. In practice it is treated as one, and the pattern above depends on it.

### Copy

[`CopyFileEx`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-copyfileexw) and the newer `CopyFile2` open both files, move the data and close them. The target is visible, and growing, from the start. To deliver a copy safely, copy to a temporary name in the target folder and then rename it.

A copy [keeps the modified date and gets a new created date](https://mskb.pkisolutions.com/kb/299648). A file can therefore look created after it was last modified. A rule that selects by age should say which date it means: “modified in the last hour” misses an old file that was copied in a minute ago.

### Delete

[`DeleteFile`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew) marks a file for deletion. By the documented rule, it goes when the last handle closes. Two results follow:

- If another program has the file open and did not share deletion, the delete fails with error 32.
- If that program did share deletion, the delete succeeds but the name can linger. Opening it then gives error 5, which looks like a permission fault and clears when the other program lets go. Newer versions of Windows can remove the name at once.

A read-only file also gives error 5 on deletion, even for an administrator.

## Finding new files

An MFT server has to notice files that arrive outside its own sessions, such as a report that an application saves to a folder. Windows offers two ways.

### Listing the folder

`FindFirstFile` returns the first match and `FindNextFile` returns the rest, one by one, until error 18 says that there are no more. A scheduled scan does this on every run, whether or not anything has changed. The cost grows with the number of files in the folder, so move processed files out.

Two details surprise people:

- **Order is not promised.** NTFS [usually returns names alphabetically](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findnextfilew), and other file systems may not. A process that depends on order must sort the list itself.
- **The size can be out of date.** A listing reads a copy of each file’s size kept in the folder. NTFS [refreshes that copy when the last handle closes](https://devblogs.microsoft.com/oldnewthing/20111226-00/?p=8813), so a file being written can show an old size, even zero, for a long time.

The second point breaks a common test. “The size has not changed for a minute, so the upload has finished” can be wrong. A better test is to try opening the file for reading without sharing writing. Error 32 means that someone is still writing. Best of all is a rename at the end, which needs no test.

Even the open test has a gap. An uploader that closes and reopens the file between blocks, or whose connection dropped, leaves a file that opens cleanly and is still incomplete.

### Watching the folder

[`ReadDirectoryChangesW`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw) asks Windows to report changes as they happen. The .NET `FileSystemWatcher` class, which many PowerShell scripts use, is built on it. It reacts quickly and costs little while nothing happens, but it has limits:

- **It can lose events.** Changes wait in a buffer of fixed size. If too many arrive at once, the whole buffer is thrown away. The program learns only that something was missed, and must list the folder to catch up.
- **It reports too early.** “File added” arrives when the file is created, usually before its contents.
- **It sees nothing while it is not running.** Files that arrive during a restart cause no event.
- **Shares are weaker.** The buffer cannot exceed 64 KB over the network, and the result depends on the server at the other end.

| | Listing on a schedule | Watching |
| --- | --- | --- |
| Delay | Up to one interval | Usually very short |
| Cost when idle | One listing every run | Almost none |
| After a restart | Finds everything still there | Misses what happened in between |
| In a burst | Slower, but complete | May lose events |

A dependable design uses both: a watch for speed, and a scan every few minutes to catch what it missed. If only one is possible, choose the scan.

## The network side

Every connected client is a **socket**, which behaves much like a file handle. The basic sequence for a server is short:

| Call | What it does |
| --- | --- |
| `bind` | Claims an address and port, such as port 22 |
| `listen` | Starts taking connections |
| `accept` | Returns a new socket for the next client |
| `recv`, `send` | Move bytes in and out |
| `closesocket` | Ends the connection |

One `recv` does not equal one `send`. TCP delivers a stream of bytes, and a block sent in one piece may arrive in several. Working out where each message ends is the job of the protocol above, such as SSH.

### Serving many clients

`recv` normally waits until data arrives. With one waiting thread for each client, a thousand idle clients need a thousand threads. Windows offers **overlapped** calls instead: the program starts an operation, carries on, and is told when it finishes. `ReadFile` and `WriteFile` can work this way too.

The notices arrive through an [I/O completion port](https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports), a queue that a small group of threads empties. Microsoft suggests about twice as many threads as processors as a starting point. This is how a Windows server can hold thousands of connections with a few dozen threads. A low thread count on a busy server is therefore not a fault in itself.

[`TransmitFile`](https://learn.microsoft.com/en-us/windows/win32/api/mswsock/nf-mswsock-transmitfile) sends a file to a socket without passing it through the program. It suits plain FTP and HTTP. SFTP, FTPS and HTTPS normally cannot use it, because the program must encrypt each block first. Encrypted transfers therefore cost more processor time.

### Network error codes

Network calls have [their own codes](https://learn.microsoft.com/en-us/windows/win32/winsock/windows-sockets-error-codes-2), starting at 10000:

| Code | Meaning | Usual cause |
| --- | --- | --- |
| 10048 | Address already in use | Another program has the port, or a second copy is running |
| 10013 | Permission denied | The port is reserved or held exclusively |
| 10054 | Connection reset by the other side | The client stopped, or a firewall cut the session |
| 10060 | Timed out | No answer: wrong address, or a firewall dropping packets |
| 10061 | Refused | The machine answered, but nothing listens on that port |

The last two separate a firewall problem from a stopped service, which saves a lot of guessing.

## Whose permissions apply

Every file call is checked against an account. For an MFT server there are three candidates: the person at the keyboard, the account the service runs as, and the user who has logged in to transfer files.

**The service account is the default.** A test that works in File Explorer proves only that your own account has access.

- `LocalSystem` has wide rights on its own machine and [acts as the computer](https://learn.microsoft.com/en-us/windows/win32/services/localsystem-account) on the network. A file share must grant access to the computer’s account, or the service must run as a named account.
- **Mapped drives belong to a login session.** `X:` on your desktop does not exist for a service. Microsoft tells services to use [the full network name](https://learn.microsoft.com/en-us/windows/win32/services/services-and-redirected-drives), such as `\\server\share\folder`. A missing drive shows up as error 3, path not found, although the path looks right to you.

**Impersonation switches the account.** The server passes a user’s name and password to [`LogonUser`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-logonuserw) and receives a token. `ImpersonateLoggedOnUser` then makes the current thread act as that user, until it switches back. Windows applies that user’s own permissions to each file call.

Microsoft adds [a warning for developers](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-impersonateloggedonuser): if impersonation fails and the program carries on, the work is done as the service account, which may have far more rights.

## Names that Windows treats specially

Partners on Linux or IBM i can send names that Windows [does not accept or changes](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file):

- **Forbidden characters:** `< > : " / \ | ? *`. Timestamps such as `10:30` are the usual culprit.
- **Reserved names:** `CON`, `PRN`, `AUX`, `NUL`, `COM1` and `LPT1` among others. Avoid them with an extension too, as in `NUL.txt`.
- **A space or full stop at the end** should be avoided. Windows tools often remove it, so the file is stored under a different name.
- **Upper and lower case are normally the same name.** `Report.csv` and `report.csv` are two files on Linux and one on Windows, so the second upload can overwrite the first.
- **Long paths.** The traditional limit is 260 characters for the whole path. Newer versions of Windows can lift it, if both the system setting and the program allow it.

## Seeing the calls: Process Monitor

[Process Monitor](https://learn.microsoft.com/en-us/sysinternals/downloads/procmon) is a free Microsoft tool that records file, registry, process and network activity as it happens. When a log says only “failed”, it shows which call failed, on which path, under which account.

1. Run it as administrator on the server, and stop the capture with the magnifying glass button.
2. Set a filter: `Process Name is` the program, and if possible `Path contains` the folder.
3. Turn on **Filter > Drop Filtered Events**, so that a busy server does not fill the page file.
4. Start the capture, repeat the fault, and stop.
5. Look down the Result column, then open the event to see the access and share mode requested.

It names operations after what the kernel receives, so they differ a little from the API:

| In Process Monitor | The call behind it |
| --- | --- |
| `CreateFile` | Any open, including folders and simple “does it exist” checks |
| `QueryDirectory` | `FindFirstFile`, `FindNextFile` |
| `NotifyChangeDirectory` | `ReadDirectoryChangesW` |
| `SetRenameInformationFile` | `MoveFileEx` within a volume |
| `SetDispositionInformationFile` | `DeleteFile` |
| `CloseFile` | `CloseHandle` |

A scan that finds one file and copies it would look roughly like this. It is an illustration, not a recording:

```
CreateFile                D:\in                   SUCCESS
QueryDirectory            D:\in\*.csv             SUCCESS
QueryDirectory            D:\in                   NO MORE FILES
CloseFile                 D:\in                   SUCCESS
CreateFile                D:\in\report.csv        SUCCESS
CreateFile                D:\out\report.csv.part  SUCCESS
ReadFile                  D:\in\report.csv        SUCCESS
WriteFile                 D:\out\report.csv.part  SUCCESS
SetBasicInformationFile   D:\out\report.csv.part  SUCCESS
CloseFile                 D:\out\report.csv.part  SUCCESS
CloseFile                 D:\in\report.csv        SUCCESS
SetRenameInformationFile  D:\out\report.csv.part  SUCCESS
```

`SetBasicInformationFile` gives the copy its modified date, and the last line gives it its final name.

Not every line that looks bad is bad. `NO MORE FILES` ends a normal listing. `NAME NOT FOUND` is often a program checking that a name is free. `BUFFER OVERFLOW` sounds alarming, but [it is harmless](https://learn.microsoft.com/en-us/archive/blogs/markrussinovich/buffer-overflows): it means that there was more information than the caller had room for. `ACCESS DENIED` and `SHARING VIOLATION` on your own files are the ones to follow up.

A trace contains paths, user names and computer names. Treat it as confidential.

### Try it: a sharing violation on purpose

Open two PowerShell windows. In the first, hold a file open for writing and share only reading:

```
$f = [IO.File]::Open("$env:TEMP\demo.txt", 'Create', 'Write', 'Read')
```

In the second, read it in two ways:

```
[IO.File]::ReadAllText("$env:TEMP\demo.txt")
$r = [IO.File]::Open("$env:TEMP\demo.txt", 'Open', 'Read', 'ReadWrite')
$r.Length
$r.Close()
```

`ReadAllText` should fail, because it does not tolerate writers. `Open` should succeed, and the length printed is 0. Run `$f.Close()` in the first window, and both work.

## What this means on a Cerberus server

Cerberus does not publish which calls it makes. The rules above apply to it as to any Windows program.

- **Network folders.** Cerberus runs as a Windows service, so [mapped drives do not work](https://support.cerberusftp.com/hc/en-us/articles/202639389-Why-can-t-Cerberus-access-my-mapped-network-drives-or-UNC-paths). Use the `\\server\share` form, and give the service account access.
- **Active Directory users.** According to the same article, Cerberus impersonates a user who logs in with an Active Directory account. Windows then checks that user’s own permissions, so two users can get different results in the same folder.
- **Folder scans.** Cerberus finds files with [a scheduled task that scans a folder](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/FolderScanningEvent.htm) and raises one event for each file. Files that are not moved or deleted are found again on the next run.
- **Files still being written.** Filter out temporary names in the scan. The [release notes](https://www.cerberusftp.com/releasenotes/) for version 11.3.4 also describe an option for exclusive locking during SFTP uploads.
- **Copies to another drive or share.** Expect the target to be visible before it is complete, unless it is written under a temporary name.

### Reading a failure

| Code | Meaning | First check |
| --- | --- | --- |
| 2 | File not found | Another job may have moved it first |
| 3 | Path not found | A mapped drive, or a missing folder |
| 5 | Access denied | Which account made the call, then read-only files and pending deletes |
| 17 | Not the same volume | The move crosses drives and copying was not allowed |
| 32 | Sharing violation | Who has the file open. Retry after a few seconds |
| 33 | Part of the file is locked | A database or application is using it |
| 53 | Network path not found | The server name, DNS and the firewall |
| 64 | Network name no longer available | The connection to a share dropped during the work |
| 80, 183 | The file already exists | The overwrite setting |
| 112 | Disk full | Free space and quotas on the target |
| 206 | Name or path too long | Folder depth plus file name |

`net helpmsg 32` at a command prompt prints the text for any of these numbers. To find who holds a file, search for its name in Resource Monitor, on the CPU tab under Associated Handles.

An SFTP client sees little of this detail. Many of these codes reach it as the single word “Failure”, so the Windows code has to come from the server’s side.

## Sources

The examples and commands were not run on a Windows server for this guide. The layout of the Process Monitor example, and the matching of its names to API calls, come from general knowledge of the tool.

**Files**

- [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew), [creating and opening files](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files), [WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile), [LockFileEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfileex), [file caching](https://learn.microsoft.com/en-us/windows/win32/fileio/file-caching) and [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers)
- [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw), [CopyFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-copyfileexw), [DeleteFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew), [permissions on copied and moved files](https://learn.microsoft.com/en-us/troubleshoot/windows-client/windows-security/permissions-on-copying-moving-files) and [file dates](https://mskb.pkisolutions.com/kb/299648) (an archived Microsoft article)
- [FindNextFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findnextfilew), [ReadDirectoryChangesW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw), [why listed sizes lag](https://devblogs.microsoft.com/oldnewthing/20111226-00/?p=8813) and [naming files](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)

**Network, accounts and errors**

- [I/O completion ports](https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports), [TransmitFile](https://learn.microsoft.com/en-us/windows/win32/api/mswsock/nf-mswsock-transmitfile) and [socket error codes](https://learn.microsoft.com/en-us/windows/win32/winsock/windows-sockets-error-codes-2)
- [LogonUserW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-logonuserw), [ImpersonateLoggedOnUser](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-impersonateloggedonuser), [LocalSystem](https://learn.microsoft.com/en-us/windows/win32/services/localsystem-account) and [services and mapped drives](https://learn.microsoft.com/en-us/windows/win32/services/services-and-redirected-drives)
- [System error codes 0 to 499](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-) and [Process Monitor](https://learn.microsoft.com/en-us/sysinternals/downloads/procmon)

**Cerberus**

- [Mapped drives and network paths](https://support.cerberusftp.com/hc/en-us/articles/202639389-Why-can-t-Cerberus-access-my-mapped-network-drives-or-UNC-paths), [folder scanning](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/FolderScanningEvent.htm) and [release notes](https://www.cerberusftp.com/releasenotes/)
