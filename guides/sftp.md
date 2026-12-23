# SFTP: how the protocol works

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> SFTP is simple: a client sends numbered requests such as open, write and close, and the server answers each one, all inside a single SSH connection. **It has no RFC.** Most software follows an expired draft from 2001.
>
> - **MFT:** SFTP is the usual choice for automated exchange with partners. This guide explains the three things that go wrong most: half-finished files, the vague “Failure” message, and slow transfers over distance.
> - **IBM i:** SFTP there is [binary only and starts in the IFS](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp), though a path can reach libraries. The same page warns that a batch job does not get the SFTP result back, so it must check that the file arrived.
> - **Db2:** SFTP cannot read a table as text. Export it to a UTF-8 file with `CPYTOIMPF`, then send the file. [The encoding guide](document-encoding.md#sending-from-ibm-i) has the command.
> - **DataPower:** It can receive files as an SFTP server, or collect them with an [SFTP poller](https://www.ibm.com/docs/en/SS9H2Y_10.6.x/commands/sftppollerhandlercommands.html), which renames a file while working on it. Keep the polled folder small: IBM describes [a poller that stopped collecting](https://www.ibm.com/support/pages/sftp-poller-frontside-handler-does-not-pick-files-directory) when the listing grew past 4 MB, at around 50,000 files.

![On IBM i, CPYTOIMPF exports a Db2 table to a UTF-8 file in the IFS. SFTP carries it unchanged to a DataPower SFTP poller, which lists the folder, matches names, renames the file in progress, processes it, then deletes or renames it.](images/sftp-ibm-path.png)

*A table’s journey from Db2 to DataPower*

## What SFTP is, and why it has no RFC

SFTP is the SSH File Transfer Protocol. It lets a client work with files on another machine over an SSH connection: list folders, read, write, rename and delete.

The name causes confusion, so it helps to separate three things:

| Name | What it is | Port |
| --- | --- | --- |
| SFTP | A file protocol that runs inside SSH | 22 |
| FTPS | FTP with TLS encryption added | 21 or 990 |
| FTP | The original protocol, unencrypted | 21 |

SFTP shares no commands, reply codes or connections with FTP. It was not made by securing FTP. It was designed separately, as part of SSH.

### The missing standard

The IETF group that produced the SSH RFCs also worked on SFTP, from 2001 to 2006. It published thirteen numbered revisions after the first and never finished. The scope kept growing, from moving files to something closer to a [full network file system](https://en.wikipedia.org/wiki/SSH_File_Transfer_Protocol), and the group decided that was outside its remit. The last draft [expired in January 2007](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-13).

That group has closed. A newer IETF group now maintains SSH, and as of December 2026 [its document list](https://datatracker.ietf.org/wg/sshm/documents/) contains no SFTP draft.

The result is an unusual situation: a protocol used everywhere, with no official specification. In practice the reference is [draft 02 from October 2001](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-02), which describes version 3 of the protocol. OpenSSH implements it, and most clients and servers aim to work with OpenSSH.

Where this guide says “the draft”, it means that document. The words matter when a client or auditor asks for “the SFTP RFC”. The accurate answer is that SSH has RFCs and SFTP does not.

## Where SFTP sits

SFTP leaves security to SSH. The draft assumes that the connection is already encrypted and that the user has already logged in. SFTP therefore has no login, no passwords and no encryption of its own.

![SFTP requests and replies sit inside a channel, inside SSH, inside one TCP connection to port 22.](images/sftp-inside-ssh.png)

*How SFTP nests inside SSH*

This split is useful when something goes wrong. If the client cannot connect or log in, SFTP has not started yet, and the problem belongs to SSH. If the client is logged in and an operation fails, the problem is in SFTP or the server’s file permissions. [The SSH guide](ssh.md) covers the first half.

Everything travels over one connection. Listings, file contents, commands and replies all share it. FTP opens a second connection for each transfer, which is why FTP needs a range of ports on the firewall and SFTP needs only one.

## Packets and request numbers

SFTP is a binary protocol. There is nothing a person could type by hand. Each packet has the same start:

| Field | Size | Purpose |
| --- | --- | --- |
| Length | 4 bytes | How much follows |
| Type | 1 byte | Which request or reply this is |
| Request number | 4 bytes | Chosen by the client and copied into the reply |
| Contents | Varies | Depends on the type |

The first exchange is slightly different. The client sends `INIT` with the highest version it supports, and the server replies with `VERSION`. They use the lower of the two. These two packets carry a version where the request number would be.

The request number is the key idea. A client can send many requests without waiting, and match each reply to its request by number. Replies may come back in a different order. The draft sets no limit on how many requests can be waiting, though software always does.

One rule protects the data. Requests that touch the same part of the same file must take effect in the order they were sent. Requests that do not overlap may run at the same time.

### Handles

Opening a file returns a **handle**, a short value that stands for the open file. Later reads and writes quote the handle instead of the name. The client treats it as an opaque token and never looks inside it.

A handle stays valid until the client closes it or the connection ends. Servers limit how many can be open, so a client that forgets to close files will eventually be refused.

### Positions

Every read and write states its own position in the file. The server does not keep a “current position” for the client. This makes resuming simple: to continue a broken transfer, the client asks for the size of the partial file and starts from there. FTP needed [a later RFC](ftp-rfc959.md) to do the same.

## Operations

Version 3 has 18 file operations. They resemble the calls a program makes to its own disk, which is why SFTP can feel like a remote drive.

| Group | Operations | What they do |
| --- | --- | --- |
| Files | `OPEN`, `READ`, `WRITE`, `CLOSE` | Work with the contents of a file |
| Folders | `OPENDIR`, `READDIR`, `MKDIR`, `RMDIR` | List, create and remove folders |
| Names | `RENAME`, `REMOVE`, `REALPATH` | Rename, delete, and turn a relative path into a full one |
| Attributes | `STAT`, `LSTAT`, `FSTAT`, `SETSTAT`, `FSETSTAT` | Read or change size, owner, permissions and times |
| Links | `READLINK`, `SYMLINK` | Read or create a symbolic link |

The server has only five kinds of answer: a status, a handle, data, a list of names, or a set of attributes. Two further packet types carry extensions.

### Opening a file

`OPEN` takes flags that say what the client intends:

| Flag | Meaning |
| --- | --- |
| `READ`, `WRITE` | Read from the file, write to it, or both |
| `CREAT` | Create the file if it does not exist |
| `TRUNC` | Empty the file if it does exist |
| `EXCL` | Fail if the file already exists |
| `APPEND` | Add to the end |

A normal upload uses `WRITE`, `CREAT` and `TRUNC` together. The old contents are gone from the moment the file is opened, before any new data arrives. If the upload then fails, the server has neither the old file nor a complete new one.

`EXCL` gives safer behaviour when a file must never be overwritten. The check and the creation happen as one step, so two clients cannot both succeed.

### Listing a folder

The client opens the folder, calls `READDIR` until the server says there is no more, and closes it. Each entry carries a name, structured attributes and a line of text for display. The draft warns that programs should not parse the display line. It exists for people, and its format varies.

A very large folder is slow for this reason: every entry must be read and sent. SFTP has no way to ask the server for only the files matching a pattern. When a client types `*.csv`, the client fetches the whole list and filters it.

### What is missing

Version 3 has no copy operation and no checksum. Copying a file on the server means downloading it and uploading it again, unless both sides support an extension. There is no text mode either, so SFTP never changes line endings. Files arrive byte for byte as they were sent.

## A full upload

This session uploads one small file under a temporary name, then renames it. The SSH login has already happened.

![The client agrees version 3, opens report.csv.part, sends three writes without waiting, receives replies out of order, closes the file and renames it to report.csv.](images/sftp-upload.png)

*An upload with SFTP version 3, after the SSH login*

Four details are worth following:

- **The writes do not wait.** Requests 2, 3 and 4 leave one after another, before any reply comes back.
- **The replies are out of order.** The answer to 4 arrives before the answer to 3. The numbers keep them straight.
- **Every write states its position.** The server could store them in any order and the file would still be right.
- **The file is safe only after `CLOSE` succeeds.** Until then, the server may still be writing. The rename comes last, so the final name never points to a partial file.

A download looks similar. The client sends `READ` requests with a position and a length, and the server answers each with data. When the client reads past the end, the server answers with the `EOF` status.

## Speed

SFTP is often called slow. The usual cause is waiting, not encryption. Each request carries a limited amount of data, and the client must hear back about each one.

![Four requests sent one at a time take about four times as long as four requests sent without waiting.](images/sftp-requests-in-flight.png)

*Waiting for each reply compared with sending ahead*

The draft asks servers to accept packets of at least 34,000 bytes, which allows 32 KB of file data in each request. If a client sends one request and waits for the reply, distance sets the speed:

| Round trip | One request at a time | 64 requests in flight |
| --- | --- | --- |
| 1 ms (same site) | 33 MB/s | The network or disk is the limit |
| 20 ms (same region) | 1.6 MB/s | 105 MB/s |
| 100 ms (another continent) | 0.3 MB/s | 21 MB/s |

These are upper limits from arithmetic: 32 KB divided by the round trip time, multiplied by the number in flight. Real transfers are slower. The pattern holds, though. A client that is fast on the local network and slow from far away is probably sending too few requests at once.

The SSH channel underneath has its own limit, called the window, and it applies as well. Both must be large enough for a fast transfer over a long distance.

### Many small files

Small files have a different problem. Each one needs at least an open, a write and a close, and many clients also check or set attributes. That is several round trips for a file that might be only 1 KB. Ten thousand small files can take far longer than one file of the same total size.

Two changes help: pack the files into one archive before sending, or use a client that transfers several files at once.

## Status codes and failures

Version 3 defines nine status codes, and two of those are for the client’s own use. The server can only choose from seven:

| Code | Name | Meaning |
| --- | --- | --- |
| 0 | `OK` | The operation worked |
| 1 | `EOF` | No more data, or no more folder entries |
| 2 | `NO_SUCH_FILE` | The file or folder does not exist |
| 3 | `PERMISSION_DENIED` | The user lacks the rights |
| 4 | `FAILURE` | Anything else |
| 5 | `BAD_MESSAGE` | The packet was malformed |
| 8 | `OP_UNSUPPORTED` | The server does not offer this operation |

Code 1 is not an error. It is how the server says that a read has reached the end.

Code 4 is the one that wastes time. A full disk, a locked file, a rename onto an existing name and a folder that is not empty all come back as “Failure”. A status can carry a message in words, but many servers send only the word itself. The real reason is usually in the server log, so look there first.

### Renaming onto an existing file

In version 3, `RENAME` fails if the new name already exists. Clients that expect to replace the file get code 4. This surprises people who are used to Unix, where renaming replaces the target.

There are three ways round it. The client can delete the old file first, which leaves a short gap with no file. It can use the OpenSSH extension `posix-rename@openssh.com`, if the server supports it. Or it can use a later version of the protocol, where a flag allows overwriting.

### When a connection drops

SFTP has no message that says “the whole file was sent”. A dropped connection leaves whatever had been written so far. The server knows the connection ended without a `CLOSE`, but another program looking at the folder sees only a file.

![Uploading straight to report.csv leaves an incomplete file visible under its final name from OPEN until CLOSE. Uploading to report.csv.part shows report.csv only after the rename, when it is complete.](images/sftp-partial-file.png)

*When a file is safe to pick up*

The same habits that protect FTP uploads work here:

- **Upload, then rename.** Send to a temporary name such as `report.csv.part`, and rename after a successful `CLOSE`. The final name appears only when the file is whole.
- **Compare sizes.** Call `STAT` after the upload and check the size.
- **Check the reply to `CLOSE`.** A server may discover a full disk only when it finishes writing. A client that ignores this reply can report success for a file that was not saved.

SSH already protects the bytes on the network against damage and tampering. These checks guard against incomplete files, not corrupted ones.

## Versions and extensions

The drafts moved through four versions. The [FileZilla project’s list](https://wiki.filezilla-project.org/SFTP_specifications) maps them:

| Version | Drafts | What changed |
| --- | --- | --- |
| 3 | 00 to 02 | The common baseline |
| 4 | 03 and 04 | File names in UTF-8, text mode, richer attributes |
| 5 | 05 | File locking, and flags that let a rename overwrite |
| 6 | 06 to 13 | Refinements to locking, links and access lists, and more status codes |

A higher version is not automatically better. OpenSSH supports only version 3, so any session with it uses version 3 whatever the other side offers. Versions 4 to 6 matter mainly between commercial products.

The drafts also changed within a version. Version 6 covers eight drafts over two years, so two products that both claim version 6 may differ in detail. If a client behaves oddly with one server, forcing version 3 is a reasonable test.

### Extensions

Software adds features to version 3 through named extensions. The server lists the ones it supports in its `VERSION` reply. These come from [OpenSSH](https://www.openssh.org/specs.html):

| Extension | What it adds |
| --- | --- |
| `posix-rename@openssh.com` | A rename that replaces an existing file |
| `fsync@openssh.com` | Ask the server to write the file to disk now |
| `statvfs@openssh.com` | Free space on the server’s disk |
| `limits@openssh.com` | The largest packets and number of handles allowed |
| `copy-data` | Copy within the server, without downloading |

A client should use an extension only if the server listed it, and have a fallback if not.

## Attributes: sizes, dates and permissions

Version 3 describes a file with up to five kinds of attribute: size, owner and group numbers, permissions, access and modification times, and extensions. Each is optional. A server can leave out what it does not know.

The design came from Unix, and it shows:

- **Permissions** are the Unix read, write and execute bits. A Windows server has a different permission system, so it can only approximate them. The permissions shown in a client may not match what the user can really do.
- **Owners** are numbers in version 3, not names. On a Windows server they usually mean little.
- **Times** are whole seconds, counted from 1970 in UTC, and held in 32 bits. The client converts them to local time. If file times look wrong by a whole number of hours, compare the time zones before suspecting the transfer.

These details matter for programs that decide what to download by date. A job that fetches “files newer than the last run” depends on the server’s clock, the time zone conversion, and whether the uploader preserved the original date. Tracking file names already fetched, or moving files after download, is more dependable.

## Choosing between SFTP, FTPS and HTTPS

All three can move files securely. They differ in what they need around them:

|  | SFTP | FTPS | HTTPS |
| --- | --- | --- | --- |
| Ports to open | One, 22 | 21 or 990, plus a passive range | One, 443 |
| Server identity | Host key, remembered by the client | Certificate | Certificate |
| User login | Password, key or both | Password, sometimes a client certificate | Password, token or single sign-on |
| Rename and delete | Yes | Yes | Depends on the application |
| Resume | Yes, by position | Yes, with extensions | Downloads yes; uploads depend on the application |
| Client needed | SFTP software | FTP software with TLS | A web browser |
| Formal standard | Expired draft | RFC 4217 | RFC 9110 and others |

SFTP suits automated exchange between organisations: one port, key login, and simple file operations. HTTPS suits people, since everyone already has a browser. FTPS remains useful where a partner’s system supports nothing else.

The missing standard is rarely a practical problem, because version 3 is so widely shared. It can matter in a contract or audit. A requirement such as “use a protocol defined by an RFC” is met by the SSH layer, but not by SFTP itself. The usual wording is “SFTP version 3 over SSH 2”.

## What this means on a Cerberus server

Cerberus supports [SFTP versions 3, 4, 5 and 6](https://support.cerberusftp.com/hc/en-us/articles/360000044160-SSH2-SFTP-Setup). The client’s version decides which is used, so most sessions are likely to be version 3. That means the short list of status codes and the strict rename rule usually apply.

- **One port.** Only port 22 needs to be open. There is no passive range, and none of the FTP data connection settings matter.
- **Folders and permissions.** SFTP itself has no idea of a “home folder”. Cerberus decides what each user can see and do, and turns a refusal into code 3 or 4.
- **Partial files.** An event rule or scheduled task that picks up files can run while an upload is still in progress. Ask clients to upload under a temporary name and rename, and set the rule to skip the temporary name.
- **File locking.** The [release notes](https://www.cerberusftp.com/releasenotes/) for version 11.3.4 describe an option to lock a file during upload for SFTP version 4 and lower. That helps with the same problem from the server’s side.
- **SCP.** The SFTP listener can also accept [SCP](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm). It is a separate, simpler protocol. A client that “uses SCP” may need that option ticked.

### Reading a failure

| Symptom | Likely cause | First check |
| --- | --- | --- |
| Cannot connect or log in | An SSH problem, before SFTP starts | [The SSH guide](ssh.md), “Reading a failure” |
| “No such file” on a path that looks right | The path is relative to a different folder | What `pwd` shows in the client |
| “Failure” on rename | A file with the new name exists | List the target folder |
| “Failure” on upload | Disk full, file locked, or a server rule | The Cerberus log at that time |
| Upload works but the client reports an error | The client tried to set the time or permissions afterwards | Switch off “preserve timestamp” in the client |
| Fast nearby, slow from far away | Too few requests in flight | The client’s buffer and request settings |

The fifth row is common. After uploading, many clients send `SETSTAT` to copy the file’s original date. If the server refuses, the client may report the whole upload as failed, although the file is complete.

An OpenSSH client shows the protocol at work: `sftp -vvv user@host` prints SFTP requests along with the SSH steps.

## Sources

- [Draft 02, SFTP version 3](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-02), October 2001, expired
- [Draft 13, SFTP version 6](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-13), July 2006, expired
- [IETF SSH maintenance group documents](https://datatracker.ietf.org/wg/sshm/documents/)
- [OpenSSH specifications](https://www.openssh.org/specs.html)
- [FileZilla list of SFTP specifications](https://wiki.filezilla-project.org/SFTP_specifications)
- [SSH File Transfer Protocol, Wikipedia](https://en.wikipedia.org/wiki/SSH_File_Transfer_Protocol), for the history
- Cerberus: [SFTP support](https://support.cerberusftp.com/hc/en-us/articles/360000044160-SSH2-SFTP-Setup), [listener settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm) and [release notes](https://www.cerberusftp.com/releasenotes/)
