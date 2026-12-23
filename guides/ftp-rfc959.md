# RFC 959: how FTP works

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> FTP is a text conversation on one connection that arranges file transfers on another. Most FTP problems, from hanging listings to corrupted files, come from that split or from the settings agreed before a transfer.
>
> - **MFT:** FTP is the oldest protocol an MFT server still has to speak. Its ideas, such as passive ports, text or binary, and “retry on 4, alert on 5”, explain most FTP and FTPS faults you will be asked about.
> - **IBM i:** The FTP server and client are [part of the base system](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp), and they can convert EBCDIC text as it travels. A save file is the opposite case: it [must go in binary, into a save file that already exists](https://www.ibm.com/support/pages/transferring-savf-one-ibm-i-another-ibm-i-using-ftp).
> - **Db2:** FTP on IBM i can read a table straight from its library. That works for text columns. Packed numbers are damaged by a text conversion, so [export those tables first](document-encoding.md#numbers-are-not-text).
> - **DataPower:** Its FTP server handler has [the same settings this guide explains](https://www.ibm.com/docs/en/SS9H2Y_10.6.x/commands/ftpserverhandlercommands.html): a passive port range, the address given to clients, and whether TLS is required.

![Text in a Db2 table goes with TYPE A and arrives readable. A save file goes with TYPE I into a save file created beforehand. A table with packed numbers is exported with CPYTOIMPF first.](images/ftp-ibmi-types.png)

*Choosing the FTP type for three kinds of IBM i data*

## What RFC 959 is

RFC 959 is the specification of the File Transfer Protocol, FTP. Jon Postel and Joyce Reynolds published it in October 1985, replacing RFC 765. It is still the base standard, [listed as Internet Standard 9](https://www.rfc-editor.org/info/rfc959), and later RFCs add to it without replacing it.

The RFC gives FTP four goals: share files, encourage the use of remote computers, hide differences between file systems, and move data reliably and efficiently. The third goal explains most of what looks odd today. In 1985 the machines on a network disagreed about character sets, byte sizes and what a file even was. FTP therefore has commands to negotiate all three.

Security is not on the list. The username, password, commands and file contents all cross the network as readable text. Encryption came later, in separate documents.

Four ideas carry the whole specification:

1. Commands and file data travel on **separate TCP connections**.
2. Either side can open the data connection, which gives **active** and **passive** mode.
3. Client and server agree on a **representation** before a transfer, and the default is text, not binary.
4. Every command gets a **three-digit reply**, and the first digit is enough to decide what to do next.

## Two connections, not one

FTP splits its work across two TCP connections. The control connection carries commands and replies. The data connection carries file contents and directory listings.

![The client and server each have a protocol interpreter and a data transfer process. The control connection joins the interpreters for the whole session. The data connection joins the transfer processes, one per transfer.](images/ftp-two-connections.png)

*The FTP model from RFC 959, section 2.3*

The client opens the control connection to port 21 on the server, and it stays open for the whole session. It uses the text conventions of Telnet, an older remote terminal protocol. That is why a person can type FTP commands by hand and read the answers.

The data connection is created when there is something to send and normally closes when that item is finished. Downloading ten files usually means one control connection and ten data connections, one after another. Listing a directory counts as a transfer too.

The RFC gives each side two parts. The **protocol interpreter** handles the conversation. The **data transfer process** handles the bytes. The names are worth knowing because the RFC uses them, shortened to PI and DTP, on almost every page.

The split has a benefit and a cost. The client can send a command, such as a cancel, while a file is still moving. The cost is that a firewall must allow two connections, and the port for the second changes from one transfer to the next.

## Active and passive mode

Before each transfer, one side listens for the data connection and the other side connects. The client chooses which, by sending `PORT` or `PASV`.

![In active mode the client sends PORT and the server opens the data connection to the client. In passive mode the client sends PASV, the server replies 227 with an address and port, and the client opens the data connection.](images/ftp-active-passive.png)

*Active and passive mode, with example addresses*

### Reading the six numbers

`PORT` and the 227 reply both describe an address as six numbers separated by commas. The first four are the IP address. The last two are the port, split into two bytes: multiply the first by 256 and add the second. Here, 195 × 256 + 80 = 50,000.

This small sum is useful when reading logs. It tells you which port the client was asked to reach, which you can compare with the firewall rules.

### Why passive mode won

The RFC’s default is active mode, with the server connecting out from port 20. That worked when every host could reach every other. Today most clients sit behind a firewall or address translation, and both usually stop a server connecting inward. RFC 959 made `PASV` optional, but [RFC 1123 made it mandatory](https://www.rfc-editor.org/rfc/rfc1123.txt) for servers in 1989.

Passive mode moves the problem to the server side, where it is easier to manage. The administrator picks a range of ports, opens it on the firewall and tells the server to use only that range.

Address translation adds one more trap. The server writes its own IP address into the 227 reply. If it only knows its private address, outside clients are told to connect somewhere they cannot reach.

### An unintended use

`PORT` accepts any address, not only the client’s own. The RFC meant this for copying files directly between two servers. It also lets an attacker make a server connect to a third machine, known as the bounce attack. [RFC 2577](https://www.rfc-editor.org/rfc/rfc2577) advises servers to refuse ports below 1024, or to disable `PORT` altogether.

## Data types, structures and modes

Before a transfer, three settings describe how the file will be sent. Nearly every modern transfer uses the same combination: image type, file structure, stream mode.

| Setting | Command | Options in RFC 959 | Default | Used today |
| --- | --- | --- | --- | --- |
| Type: what the bytes mean | `TYPE` | ASCII (`A`), EBCDIC (`E`), image (`I`), local byte size (`L`) | ASCII | Image |
| Structure: how the file is organised | `STRU` | File (`F`), record (`R`), page (`P`) | File | File |
| Mode: how it is packed for the wire | `MODE` | Stream (`S`), block (`B`), compressed (`C`) | Stream | Stream |

### Type: the setting that corrupts files

The default type is ASCII. In ASCII type the sender converts each line ending to carriage return plus line feed (CRLF), and the receiver converts it to whatever its own system uses. That is helpful for a text file moving between Windows and Unix.

It is destructive for anything else. A ZIP, PDF or image contains bytes that happen to look like line endings, and converting them breaks the file. The transfer still ends with a success reply, because from the protocol’s point of view nothing went wrong.

Image type sends the bytes untouched. Clients should send `TYPE I` before any file that is not plain text, and most send it by default. If a file arrives a slightly different size and will not open, check the type first.

The type also changes the reported size. RFC 3659 gives the example of [one file that is 1,830 bytes in image type and 1,942 in ASCII](https://www.rfc-editor.org/rfc/rfc3659), because each line gains a byte. A size check is only meaningful when both sides count in image type.

### Structure: files, records and pages

File structure treats a file as one continuous run of bytes. Record structure suits mainframe files made of records, and page structure suits files stored as separate indexed pages. Outside mainframe work, both can be ignored.

### Mode: how the end of a file is marked

Stream mode sends the bytes with nothing around them. With file structure, the end of the file is signalled by [closing the data connection](https://www.w3.org/Protocols/rfc959/3_DataTransfer.html). This has two consequences:

- Every transfer needs a new data connection, since the last one was closed to mark the end.
- The data connection cannot tell a finished file from one cut short. Both look like a close. Only the reply on the control connection says which it was.

Block mode puts a three-byte header in front of each block, holding flags and a byte count. The end of the file is then explicit, and the connection can be reused. Compressed mode adds simple run-length encoding, which replaces repeated bytes with a count. Few current servers or clients offer either.

## Commands

RFC 959 defines 33 commands. Each is a word of three or four letters, sometimes followed by a space and an argument, and ends with CRLF. Case does not matter in the command word: `RETR` and `retr` are the same. Case in a file name depends on the server.

The commands fall into three groups: access control, transfer parameters and file service. These are the ones that appear in everyday logs:

| Command | What it does | Worth knowing |
| --- | --- | --- |
| `USER`, `PASS` | Log in | Sent as readable text unless TLS is on |
| `CWD`, `CDUP`, `PWD` | Change directory, go up one, show the current one | The server remembers the directory for the session |
| `TYPE` | Set the representation | Stays set until changed |
| `PORT` | Client says where it is listening | Starts active mode |
| `PASV` | Client asks the server to listen | Starts passive mode |
| `LIST` | Detailed directory listing | Format is not standardised; meant for people |
| `NLST` | Names only | Meant for programs |
| `RETR` | Download a file | Needs a data connection |
| `STOR` | Upload a file | Replaces an existing file of the same name |
| `STOU` | Upload under a unique name | The server picks the name |
| `APPE` | Append to a file | Creates the file if it is missing |
| `REST` | Set a restart point | Must come right before the transfer |
| `RNFR`, `RNTO` | Rename from, rename to | A pair; `RNTO` must follow directly |
| `DELE`, `MKD`, `RMD` | Delete a file, make or remove a directory |  |
| `ABOR` | Cancel the transfer in progress | Sent on the control connection |
| `NOOP` | Do nothing | Often used to keep a session alive |
| `QUIT` | End the session | A running transfer finishes first |

Three points cause most of the confusion.

**Listings are transfers.** `LIST` and `NLST` send their output over a data connection. A client that logs in but hangs on the directory listing has a working control connection and a blocked data connection. This is the classic symptom of a firewall problem.

**`LIST` has no fixed format.** The RFC leaves the layout to the server. Clients guess at it, usually expecting Unix `ls -l` or Windows `dir` style. The later `MLSD` command fixes this with a machine-readable listing.

**What people type is not what is sent.** `get`, `put`, `ls` and `binary` belong to the command-line client. On the wire they become `RETR`, `STOR`, `LIST` or `NLST`, and `TYPE I`. Server logs show the second form.

The remaining commands are rarely seen. `SMNT` mounts a file system, `ACCT` supplies an account name, `ALLO` reserves space and `REIN` resets the login. `SITE` is a doorway for server-specific extras, while `SYST`, `STAT` and `HELP` return information.

The RFC’s [minimum implementation](https://www.w3.org/Protocols/rfc959/5_Declarative.html) is only nine commands: `USER`, `QUIT`, `PORT`, `TYPE`, `MODE`, `STRU`, `RETR`, `STOR` and `NOOP`. Neither `PASS` nor `PASV` is on it.

## Reply codes

Every reply starts with three digits and then text. The digits are for the program and the text is for people. Servers may change the wording, but not the meaning of the number.

The first digit says how things stand:

![1xx means started, so wait. 2xx means done, so send the next command. 3xx means half way, so send the rest, such as the password. 4xx means failed for now, so retry the same command later. 5xx means failed for good, so raise an alert and do not retry unchanged.](images/ftp-reply-digits.png)

*What to do for each first digit*

The second digit says which area the reply is about: 0 for syntax, 1 for information, 2 for connections, 3 for login and 5 for the file system. So 425 can be read without a table: a temporary failure (4) about a connection (2).

The split between 4 and 5 is the most useful part for automation. A script that retries on 4 and raises an alert on 5 is following the specification. [RFC 1123 tells clients](https://www.rfc-editor.org/rfc/rfc1123.txt) to decide on the first digit alone, since servers vary in the other two.

These codes cover most of what a log will show:

| Code | Meaning | Usual cause |
| --- | --- | --- |
| 150 | Opening the data connection | Normal start of a transfer |
| 220 | Service ready | Greeting on connect |
| 226 | Transfer complete, closing data connection | Normal end of a transfer |
| 227 | Entering passive mode | Carries the address and port to use |
| 230 | Logged in |  |
| 250 | File action completed | `CWD`, `DELE` or `RNTO` worked |
| 331 | Username accepted, send password | Sent for unknown users too on many servers |
| 350 | Waiting for the second half | After `RNFR` or `REST` |
| 421 | Service closing the connection | Idle timeout, shutdown or too many users |
| 425 | Cannot open the data connection | Firewall or address translation |
| 426 | Connection closed, transfer aborted | Network drop or cancelled transfer |
| 450 | File unavailable for now | Often locked by another program |
| 530 | Not logged in | Wrong password, or login refused |
| 550 | File unavailable | Missing file, or no permission |
| 553 | File name not allowed | Name breaks a server rule |

A reply can span several lines. The first line has a hyphen after the code, as in `220-Welcome`. The last line repeats the code followed by a space. A client must keep reading until it sees that final line, and simple scripts that read one line at a time often get this wrong.

## A full session

This session logs in, uploads one file in passive mode, renames it and leaves. It uses most of what the sections above describe.

![A passive-mode upload: log in, TYPE I, PASV, open the data connection, STOR, send the file, reply 226, rename with RNFR and RNTO, then QUIT.](images/ftp-upload-session.png)

*A complete passive-mode upload session*

Four details are worth following in the diagram:

- **The server speaks first.** The client waits for 220 before sending anything.
- **The upload gets two replies.** 150 means the transfer is starting, and 226 means it is done. A log with 150 and no 226 shows a transfer that never finished.
- **The client closes the data connection.** On an upload the client is the sender, so its close marks the end of the file. On a download the server closes instead.
- **350 appears in the middle of the rename.** The first digit, 3, says the server is waiting for the second half.

The order of steps can vary slightly. Some clients open the data connection straight after the 227 reply, and others wait until they have sent `STOR`. Both are normal.

## Failure and restart

FTP relies on TCP to deliver bytes intact and in order, and adds no checksum of its own. A 226 reply means the server believes the transfer finished. It does not prove that the two copies match.

### Truncated uploads

Uploads carry a particular risk. In stream mode the client marks the end of the file by closing the data connection, and it never states the length in advance. If the client program dies and its connection closes cleanly, the server can take the partial file as complete.

Two habits guard against this. Neither is in the RFC, but both use its commands:

- **Upload, then rename.** Send the file as `report.csv.part`, then use `RNFR` and `RNTO` to give it the final name. Set anything that watches the folder to skip the `.part` name.
- **Compare sizes.** After the transfer, ask the server for the size with the later `SIZE` command, in image type.

### Restarting

RFC 959 allows restart [only in block and compressed modes](https://www.w3.org/Protocols/rfc959/3_DataTransfer.html). The sender places markers in the data, and after a failure the client sends `REST` with the last marker, followed by the transfer command.

Since almost everyone uses stream mode, this was little help in practice. [RFC 3659](https://www.rfc-editor.org/rfc/rfc3659) later defined `REST` for stream mode, where the argument is simply a byte offset. `REST 1048576` followed by `RETR` skips the first mebibyte. The “resume” button in a modern client does this.

### Aborting

`ABOR` cancels a transfer from the control connection while data is flowing. If a transfer was running, the server answers 426 for the transfer and then 226 for the abort. Many clients skip this and just close the connections.

### Idle control connections

During a long transfer the control connection sits silent. A firewall may drop it as idle, so the file arrives but the final 226 never does. RFC 1123 asks servers for a configurable idle timeout of at least five minutes by default, but it cannot govern the firewalls in between.

## What later RFCs changed

A server built from RFC 959 alone would struggle on a modern network. These documents fill the gaps:

| Document | Year | What it adds |
| --- | --- | --- |
| [RFC 1123](https://www.rfc-editor.org/rfc/rfc1123.txt) | 1989 | Corrections to RFC 959. Servers must support `PASV`, and the minimum command list grows |
| RFC 2228 | 1997 | The security framework: `AUTH`, `PBSZ` and `PROT` |
| RFC 2389 | 1998 | `FEAT`, which lists the extensions a server supports |
| [RFC 2428](https://www.rfc-editor.org/rfc/rfc2428.txt) | 1998 | `EPRT` and `EPSV`, which work with IPv6 and address translation |
| RFC 2640 | 1999 | File names in UTF-8 |
| [RFC 4217](https://datatracker.ietf.org/doc/html/rfc4217) | 2005 | FTP over TLS, known as FTPS |
| [RFC 3659](https://www.rfc-editor.org/rfc/rfc3659) | 2007 | `SIZE`, `MDTM`, `MLSD`, and restart in stream mode |
| RFC 7151 | 2014 | `HOST`, so one address can serve several named sites |

### How FTPS fits on top

RFC 4217 keeps every RFC 959 command and wraps the connections in TLS. The client connects to port 21 as usual and sends `AUTH TLS`. The server answers 234, the two sides negotiate TLS, and the login that follows is encrypted.

The data connection is protected separately. It starts out clear, and the client must send `PBSZ 0` and then `PROT P` to encrypt it. A session can therefore have an encrypted password and readable files, if `PROT P` is missing and the server allows it.

This arrangement is called explicit FTPS. Implicit FTPS uses port 990 and starts TLS at once, with no `AUTH` command. RFC 4217 does not define it, but many products support it.

Encryption also has a side effect on firewalls. Many firewalls read the control connection to learn which data port to open. Once it is encrypted they cannot, so the passive port range has to be opened by hand.

## What this means on a Cerberus server

RFC 959 describes Cerberus’s FTP and FTPS listeners. It does not describe SFTP, even though the names are close. SFTP is a different protocol that runs inside SSH, and nothing above about data connections, `PASV`, `TYPE` or three-digit replies applies to it.

|  | FTP | FTPS, explicit | FTPS, implicit | SFTP |
| --- | --- | --- | --- | --- |
| Defined by | RFC 959 | RFC 959 + RFC 4217 | Convention | [Expired IETF draft](https://datatracker.ietf.org/doc/html/draft-ietf-secsh-filexfer-13) |
| [Default port in Cerberus](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm) | 21 | 21 | 990 | 22 |
| Connections | Control + data | Control + data | Control + data | One |
| Encryption | None | TLS, after `AUTH TLS` | TLS from the start | SSH |
| Commands | Text | Text | Text | Binary packets with request numbers |
| Passive ports to open | Yes | Yes | Yes | No |

So the first question about any transfer problem is which protocol the client is using. If the answer is SFTP on port 22, look at SSH keys, permissions and the SFTP log lines, not at passive ports.

For FTP and FTPS clients, four Cerberus settings map directly to ideas in the RFCs:

- **Passive port range.** Set it under [Server Manager > Protocols > FTP and FTPS](https://support.cerberusftp.com/hc/en-us/articles/38912861871891-What-ports-and-URLs-do-I-need-to-open-on-my-Cerberus-FTP-Server), and open the same range on the firewall.
- **PASV IP.** This is the address placed in the 227 reply. Behind address translation it must be the public address, or outside clients will try to reach a private one.
- **Require Secure Control.** Allows only control connections that use TLS, so a plain-text login is refused.
- **Require Secure Data.** Refuses data connections without TLS, which closes the missing `PROT P` gap.

### Reading a failure

| Symptom | Likely cause | First check |
| --- | --- | --- |
| Login works, listing hangs | Data connection blocked | Passive range open on the firewall |
| Client tries a private address | Wrong address in the 227 reply | PASV IP setting |
| Plain FTP works, FTPS listing hangs | Firewall cannot read the encrypted port number | Passive range opened by hand |
| File arrives but will not open | Sent in ASCII type | `TYPE` in the log before the transfer |
| Partial file was processed | Upload cut short, or read too early | Upload under a temporary name, then rename |
| 550 on a file that exists | Permission, path or letter case | `PWD` and the user’s folder rights |

## Sources

The RFC itself is about 70 pages. Sections 2, 3 and 4 repay reading in full.

- [RFC 959, File Transfer Protocol](https://www.rfc-editor.org/rfc/rfc959.html), with W3C copies of [section 3, data transfer](https://www.w3.org/Protocols/rfc959/3_DataTransfer.html), [section 4, commands and replies](https://www.w3.org/Protocols/rfc959/4_FileTransfer.html) and [section 5, minimum implementation](https://www.w3.org/Protocols/rfc959/5_Declarative.html)
- [RFC 1123, host requirements](https://www.rfc-editor.org/rfc/rfc1123.txt), section 4.1
- [RFC 2428, IPv6 and address translation](https://www.rfc-editor.org/rfc/rfc2428.txt)
- [RFC 2577, FTP security considerations](https://www.rfc-editor.org/rfc/rfc2577)
- [RFC 3659, extensions to FTP](https://www.rfc-editor.org/rfc/rfc3659)
- [RFC 4217, FTP over TLS](https://datatracker.ietf.org/doc/html/rfc4217)
- [Cerberus listener settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm) and [ports to open](https://support.cerberusftp.com/hc/en-us/articles/38912861871891-What-ports-and-URLs-do-I-need-to-open-on-my-Cerberus-FTP-Server)
