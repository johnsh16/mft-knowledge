# FTP and SFTP: what is different

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> FTP and SFTP do the same job and share almost nothing else. FTP uses two connections and sends everything as readable text. SFTP uses one encrypted connection inside SSH. For a new setup, choose SFTP unless the other side can only do FTPS, which is FTP with encryption added.
>
> - **MFT:** Moving partners off FTP is regular MFT work. The jobs that break are the ones that relied on something FTP did quietly, and this guide lists them.
> - **IBM i:** The choice changes your data. [FTPS is part of the base system and can convert EBCDIC; SFTP is a separate product and never converts](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp). A job moved from one to the other can succeed and deliver unreadable text.
> - **Db2:** Before a switch to SFTP, change the job to [export the table as UTF-8](document-encoding.md#sending-from-ibm-i), and compare one real file.
> - **DataPower:** It can take SFTP from a partner and [use an FTP server behind it](https://www.ibm.com/support/pages/using-sftp-server-front-side-handler-access-absolute-paths), so the partner can move before the older system does.

![A partner sends by SFTP to DataPower, which has an SFTP handler in front and an FTP connection behind. An older system receives by FTP.](images/ftp-vs-sftp-datapower.png)

*DataPower between two protocols*

## Three names, two families

The names suggest that SFTP is a secure edition of FTP. It is not. There are two families, and one of them has two members:

| Name | Family | In one line |
| --- | --- | --- |
| FTP | FTP | The original from 1985, with no encryption |
| FTPS | FTP | The same protocol, with its connections wrapped in TLS |
| SFTP | SSH | A different protocol, carried inside an SSH connection |

An FTP client can become an FTPS client by adding TLS. It cannot become an SFTP client without a whole second protocol. Programs such as FileZilla and WinSCP offer both because their authors built both.

The short names cause real mistakes. A partner who asks for “secure FTP” may mean either FTPS or SFTP. Settle it with one question: **which port?** Port 22 means SFTP. Port 21 or 990 means the FTP family.

One more name can mislead a search. [RFC 913](https://www.rfc-editor.org/info/rfc913) from 1984 describes a Simple File Transfer Protocol, also shortened to SFTP. It used port 115, had no encryption, and is now marked historic. It has nothing to do with the SFTP in use today, which [has no RFC](sftp.md).

### The differences at a glance

|  | FTP | FTPS | SFTP |
| --- | --- | --- | --- |
| Connections | Two: control and data | Two: control and data | One |
| Ports on the server | 21, plus a passive range | 21 or 990, plus a passive range | 22 |
| Encryption | None | TLS | SSH |
| Server proves itself with | Nothing | A certificate | A host key |
| User logs in with | Password | Password, sometimes a certificate too | Password, key or both |
| Commands | Readable text | Readable text inside TLS | Binary packets |
| Text conversion | Yes, if asked | Yes, if asked | Not in the common version |
| Defined by | RFC 959 | RFC 959 and RFC 4217 | Expired drafts |

The rest of this guide explains the rows that cause trouble in practice.

## Connections and firewalls

This is the difference that administrators meet first.

![FTP opens a control connection to port 21 and a new data connection to a different port for each listing and file. SFTP sends everything over one connection to port 22.](images/ftp-vs-sftp-connections.png)

*Connections through a firewall, FTP compared with SFTP*

FTP keeps a control connection open for commands and opens a new data connection for every file and every folder listing. In passive mode, the usual choice today, the server picks a port for each one from a range. The firewall must allow that whole range.

SFTP puts everything on one connection. Commands, listings and file contents are all packets on port 22. There is nothing else to open and nothing to negotiate.

Three practical results follow:

- **Firewall rules.** SFTP needs one port. FTP needs port 21 and a passive range that matches on the server and the firewall.
- **Address translation.** An FTP server states its own IP address in its reply to `PASV`. If that is a private address, outside clients cannot reach it. SFTP never sends an address, so this fault cannot happen.
- **Half-working sessions.** With FTP, login can succeed while listings and transfers hang, because they use different connections. With SFTP, if the login works, the network path for files works too.

### Why adding encryption makes FTP harder

Many firewalls help plain FTP along. They read the control connection, see which port was agreed, and open it for a moment. FTPS encrypts that conversation, so the firewall can no longer read it. A setup that worked with FTP can therefore fail as soon as TLS is switched on. The cure is to open the passive range by hand.

SFTP has no such step. Encryption was there from the start, and there is no second port to discover.

### Long transfers

During a long FTP transfer the control connection sits silent while the data connection is busy. A firewall may drop the silent one as idle. The file arrives, but the final reply does not, and the client reports a failure. SFTP avoids this because the busy connection and the control connection are the same one.

## What the network can see

Plain FTP hides nothing. Anyone who can capture the traffic can read the user name, the password, the file names and the contents.

![Password, commands, listings and file contents are all readable in FTP. In FTPS without PROT P the listings and files are readable. In FTPS with PROT P and in SFTP all four are encrypted.](images/ftp-vs-sftp-readable.png)

*What someone watching the network can read*

SFTP encrypts all of it. SSH sets up encryption before the login, so the password is never sent in the open. Some SSH greeting text is readable, such as the version of the server software. So are the addresses, the time and the rough amount of data, and TLS does not hide those either.

FTPS can match this, but it depends on settings. The client asks for encryption in two separate steps:

1. `AUTH TLS` protects the control connection, including the password.
2. `PROT P` protects the data connections.

If the second step is missing and the server allows it, the password is safe and the files are readable. [RFC 4217](https://datatracker.ietf.org/doc/html/rfc4217) calls this level “clear”. The session looks secure to the user, because the client did connect with TLS.

This is the main security difference between the two encrypted options. An SFTP connection cannot be partly encrypted by mistake. An FTPS server needs to be told to refuse sessions that are.

### Damage and tampering

Plain FTP adds no check of its own on the bytes in transit. SSH and TLS both attach a check to every piece of data, so altered data is rejected and the connection ends. Neither one tells you that the file was complete, which is a separate problem covered below.

## Proving who is who

Encryption is only useful if the right server is at the other end. The two families answer that question differently.

**FTPS uses a certificate**, as a website does. An authority that the client already trusts has signed it. The client can check a server it has never seen before, as long as the name and dates are right.

**SFTP uses a host key.** Usually no authority is involved. The client shows a fingerprint on the first connection, a person confirms it, and the client remembers the key. If the key changes later, the client refuses or warns.

|  | FTPS certificate | SFTP host key |
| --- | --- | --- |
| First connection | Checked automatically | A person should compare the fingerprint |
| Expires | Yes, so it must be renewed | No |
| Typical failure | Expired, wrong name, or self-signed | Key changed after a rebuild or a move |
| What partners need from you | Nothing, with a public authority | The fingerprint, sent by a separate route |

Each has a cost. A certificate stops every client on the day it expires. A host key lasts for years, but changing it affects every client at once, and automated clients simply stop. Either change should be announced in advance.

### Logging in

Plain FTP offers a user name and a password. FTPS can also ask the client for a certificate, though this is less common.

SFTP adds key login. The client keeps a private key and the server holds the matching public key. No secret crosses the network, and there is no password to expire or be guessed. This suits scheduled jobs well, and it is a common reason to prefer SFTP for them. [The SSH guide](ssh.md) explains how it works.

## The conversation: text against packets

FTP was designed so that a person could type it. Commands are words, and replies are three-digit numbers followed by text. SFTP was designed for programs. Requests are small binary packets, each with a number, and the reply carries the same number.

The same jobs look like this in each protocol:

| Job | FTP command | SFTP request |
| --- | --- | --- |
| Download | `RETR` | `OPEN`, `READ` repeated, `CLOSE` |
| Upload | `STOR` | `OPEN`, `WRITE` repeated, `CLOSE` |
| List a folder | `LIST`, `NLST` or `MLSD` | `OPENDIR`, `READDIR` repeated, `CLOSE` |
| Change folder | `CWD` | None; the client keeps track |
| Rename | `RNFR`, then `RNTO` | `RENAME` |
| Delete | `DELE` | `REMOVE` |
| Get the size | `SIZE` | `STAT` |
| Set the date | Not in the RFCs; some servers add a command | `SETSTAT` |

The pattern in the table is the real difference in design. FTP asks for a whole job: “send me this file”. SFTP works in small steps, much as a program uses its own disk: open, read a piece at a position, close.

The small steps make SFTP more flexible. A client can read the middle of a file, or work on several files at once over one connection. They also mean more messages, which matters for speed.

The commands that people type hide all this. `get`, `put`, `ls` and `cd` work in both the `ftp` and `sftp` command-line programs, so a session looks nearly the same on screen. The server logs look quite different.

### Folder listings

FTP’s `LIST` returns text laid out for people, and the RFC does not fix the format. Clients have to guess at it, and sometimes guess dates or sizes wrongly. The later `MLSD` command fixes this where both sides support it.

SFTP returns each entry with its size, times and permissions in fixed fields. There is nothing to guess. Scripts that used to pick apart an FTP listing can usually be made much simpler.

## What happens to the file’s contents

This difference is the one most likely to break a job when it moves from FTP to SFTP, and it does so without an error.

FTP has a transfer type. In **ASCII type** it converts text as it travels, changing line endings between Windows and Unix. With an IBM system it can also convert between EBCDIC and ASCII. In **image type**, also called binary, it changes nothing.

The version of SFTP that most software uses, version 3, has no such setting. It moves bytes exactly as they are. Version 4 and later have a text mode, but both sides must support it.

| Case | FTP in ASCII type | SFTP version 3 |
| --- | --- | --- |
| Text file, Windows to Unix | Line endings converted | Windows line endings kept |
| EBCDIC text from an IBM i | Can be converted to ASCII | Arrives as EBCDIC |
| ZIP, PDF or image | Damaged | Arrives intact |

Neither column is better. SFTP never damages a binary file, which removes a classic FTP fault. In exchange, any conversion that FTP did quietly must now be done by something else, before or after the transfer. [The document encoding guide](document-encoding.md) covers this in detail.

One exception can confuse a test. Some clients do their own conversion. [WinSCP picks text or binary mode from the file name](https://winscp.net/eng/docs/transfer_mode) by default, and with SFTP version 3 it converts the text itself. The same file can then arrive differently from WinSCP and from a script. For an exact copy, set the client to binary.

## Errors and retries

FTP’s replies say more. The first digit separates “try again later” (4) from “do not retry unchanged” (5). A script can use that rule without knowing the individual codes.

SFTP version 3 gives the server only a handful of status codes, and none of them means “temporary”. Many different problems share the single code 4, “Failure”.

| Situation | FTP reply | SFTP version 3 status |
| --- | --- | --- |
| File not found | 550 | 2, no such file |
| No permission | 550 | 3, permission denied |
| File locked by another program | 450 | 4, failure |
| Disk full | 452 or 552 | 4, failure |
| Wrong password | 530 | None; SSH refuses the login first |
| Data connection blocked | 425 | Cannot happen |

These are the usual pairings, and servers vary. SFTP is clearer in one place: FTP’s 550 covers both a missing file and a refused one, while SFTP separates them.

For scripts, the lesson is to rewrite the retry rule when changing protocol. With SFTP, retry a failure a few times with a pause, then alert someone. Do not retry codes 2 and 3, because waiting is unlikely to fix them.

## Speed

SFTP has a reputation for being slow, and Cerberus’s own support page [says it is slower than FTP and FTPS](https://support.cerberusftp.com/hc/en-us/articles/203333215-Why-is-SSH2-SFTP-so-much-slower-than-FTP-and-FTPS-). The size of the gap depends on the files and the distance.

### One large file

FTP has the simpler job. After the setup, the file flows down its own connection with nothing added and nothing to acknowledge except TCP’s own traffic.

SFTP cuts the file into requests, often 32 KB each, and expects a reply to every one. A good client keeps many requests in flight, so the waiting overlaps. A poor client waits for each reply, and then distance decides the speed. SSH also encrypts everything on one connection, which [usually keeps one processor core busy](https://winscp.net/eng/docs/faq_slow) and can become the limit on a fast network.

On a local network with a good client, the difference is often too small to matter. Across a continent, or with an old client library, it can be large.

### Many small files

Here the picture changes, because FTP needs a new data connection for every file.

![Uploading a small file takes four round trips in FTP: PASV, connect, STOR, data. It takes three in SFTP: OPEN, WRITE, CLOSE.](images/ftp-vs-sftp-round-trips.png)

*Round trips to upload one small file*

Counting the waits gives a fair idea. An FTP client that does one step at a time waits about four times for each small file. SFTP needs about three, and it can overlap work on several files over the same connection. FTPS is worse than FTP, because each new data connection also needs a TLS handshake.

With a round trip of 50 ms, those counts come to about 200 ms a file for FTP and 150 ms for SFTP. For ten thousand files, that is about 33 minutes against 25, before any data is counted. These are sums, not measurements, and real clients add steps of their own.

For both protocols the best answer is the same: pack small files into one archive, or run several transfers at once.

## When a transfer is cut short

Neither protocol delivers a file as one all-or-nothing step. Both can leave a partial file under the final name.

|  | FTP | SFTP |
| --- | --- | --- |
| How the end is marked | The sender closes the data connection | The client sends `CLOSE` |
| Can the server spot a broken upload? | Not always; a clean close looks like the end | Yes; the connection ended without `CLOSE` |
| Proof of success | The 226 reply | `OK` in reply to `CLOSE` |
| Resuming | `REST`, added for normal use by RFC 3659 | Built in; every request states its position |
| Renaming onto an existing file | Up to the server | Fails in version 3, unless an extension is used |

SFTP is a little safer here, since the server knows that an upload was unfinished. That knowledge helps only if the server acts on it. A program watching the folder sees a file either way.

The defence is the same for both: upload under a temporary name, then rename. The last row matters when a job replaces the same file each day. With FTP the rename may simply work. With SFTP version 3 the client must delete the old file first, or use an extension that allows replacing.

## Which one to use

![If the other side can use SFTP and the job needs no text conversion, use SFTP. If it needs conversion, export as UTF-8 first and then use SFTP. If the other side cannot use SFTP but can use FTPS, use FTPS with both parts encrypted. Otherwise use plain FTP, on your own network only.](images/ftp-vs-sftp-choice.png)

*Choosing a protocol*

- **SFTP** is the sensible default for a new connection between two organisations. It needs one port, is always fully encrypted, and lets scheduled jobs log in with a key.
- **FTPS** suits a partner whose system has no SFTP support, or a policy that requires certificates from an authority. Require encryption on both connections, and open the passive range.
- **Plain FTP** should be kept for cases where nothing else is possible, on a network you control, with data that is not sensitive. Web browsers have dropped it: [Chrome removed FTP in version 95](https://developer.chrome.com/blog/deps-rems-95), in 2021.

Two situations favour FTPS more than people expect. An IBM i job that relies on text conversion keeps working with FTPS. [IBM’s comparison](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp) also notes that its FTPS client fits batch programs better than its SFTP client. And where a company already manages certificates well, host key fingerprints are one more thing to track.

A requirement may also say “a protocol defined by a published standard”. FTPS meets that. SFTP does so only for the SSH layer.

## Moving a partner from FTP to SFTP

Most trouble comes from things that FTP did without being asked. Work through this list before the switch:

1. **Find out what the job does now.** Look in the FTP log for `TYPE A`. If it is there, the job relies on text conversion, or at least uses it.
2. **Exchange keys and fingerprints.** The partner sends a public key, never a private one. You send the host key fingerprint by a separate route, such as a phone call.
3. **Open port 22** from the partner’s addresses.
4. **Check the starting folder.** The same user may land somewhere different, and saved paths may be full or relative.
5. **Replace the script’s error handling.** Three-digit codes no longer exist.
6. **Check how the job replaces files.** A rename onto an existing name may now fail.
7. **Compare a real file byte for byte.** Look at line endings and accented letters, not only the size.
8. **Run both for a while,** then switch the FTP account off. An old account left on is still a way in, with a password that has crossed the network in the open.

Change that password if it was used anywhere else.

## What this means on a Cerberus server

Cerberus speaks all three protocols, on separate listeners. [The default ports](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm) are 21 for FTP and explicit FTPS, 990 for implicit FTPS, and 22 for SFTP. Each family has its own settings:

| Concern | FTP and FTPS | SFTP |
| --- | --- | --- |
| Server identity | The TLS certificate | The SSH host keys |
| Refusing weak sessions | Require Secure Control and Require Secure Data | Always encrypted; choose the algorithms |
| Firewall | Port 21 or 990, and the passive range | Port 22 |
| Address settings | PASV IP, behind address translation | None |
| User login | Password | [Password, key or both](https://www.cerberusftp.com/features/transfer-security/ssh-sftp-public-key-authentication/) |

Port 21 deserves a check. Plain FTP and explicit FTPS share it, so an open port 21 does not say whether encryption is required. With **Require Secure Control** and **Require Secure Data** on, sessions without TLS are refused.

Renewing the TLS certificate does not affect SFTP users, unless the same key also serves as the host key. Replacing the host key does not affect FTPS users.

### Reading a failure

Ask which protocol first. The same complaint has different causes:

| Complaint | If it is FTP or FTPS | If it is SFTP |
| --- | --- | --- |
| “It cannot connect” | Port 21 or 990 blocked | Port 22 blocked, or no algorithm in common |
| “It says the server is not trusted” | Certificate expired, wrong name or self-signed | Host key is new or has changed |
| “It logs in, then hangs” | Passive range blocked, or a private PASV address | Rare; look at the client and the server log |
| “The login is refused” | Wrong password, or TLS is required | Wrong key, or a second method is needed |
| “The file is garbled” | ASCII type used on a binary file | A conversion that FTP used to do is missing |
| “It is slow” | Many small files, each with a new connection | Too few requests in flight, or a busy processor core |
| “It just says failure” | Read the three-digit code | Code 4; the reason is in the server log |

One common mix-up has its own symptom. A client set to FTP but pointed at port 22, or the reverse, connects and then stops with a confusing message. Each side is waiting for a greeting the other will never send in that form. If the port and the protocol setting do not match, fix that before anything else.

## Sources

The guides to [FTP](ftp-rfc959.md), [SFTP](sftp.md) and [SSH](ssh.md) give the detail behind each side and list more sources.

- [RFC 959, File Transfer Protocol](https://www.rfc-editor.org/rfc/rfc959.html), and [RFC 3659, extensions to FTP](https://www.rfc-editor.org/rfc/rfc3659)
- [RFC 4217, FTP over TLS](https://datatracker.ietf.org/doc/html/rfc4217)
- [Draft 02, SFTP version 3](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-02), October 2001, expired
- [RFC 913, Simple File Transfer Protocol](https://www.rfc-editor.org/info/rfc913), historic and unrelated
- [IBM: FTPS compared with SFTP](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp)
- WinSCP: [transfer modes](https://winscp.net/eng/docs/transfer_mode) and [slow transfers](https://winscp.net/eng/docs/faq_slow)
- [Chrome 95 removals](https://developer.chrome.com/blog/deps-rems-95)
- Cerberus: [listener settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm), [SFTP speed](https://support.cerberusftp.com/hc/en-us/articles/203333215-Why-is-SSH2-SFTP-so-much-slower-than-FTP-and-FTPS-) and [FTPS and SFTP compared](https://www.cerberusftp.com/blog/ftps-vs-sftp-understanding-the-difference/)
