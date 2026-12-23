# MFT overview: how the pieces fit together

23 December 2026. About 8 minutes to read.

> **TL;DR**
>
> Every file transfer has to answer the same six questions: can the two sides connect, is this the right server, who is the user, what was asked, is the file whole, and what do its bytes mean? Most of the guides here answer one or two of them. One more explains what starts the transfer in the first place.
>
> - **MFT:** Managed file transfer is the work of getting all six right every time, without a person watching. Once you know which question failed, you know which guide, which log and which team to go to.
> - **IBM i:** It is often where a file starts or ends. It matters most for the last question, because its text is usually EBCDIC and most other systems expect UTF-8.
> - **Db2:** A table usually has to be exported to a text file before it travels. That step decides whether the numbers and accents survive.
> - **DataPower:** It sits in the middle and answers the first four questions twice: once for the partner in front, and once for the system behind.

![Six stacked layers, from the bottom: can the two sides connect, is this the right server, who is the user, what was asked and what came back, is the file whole and safe, and what do the bytes mean. Beside each is the guide to read.](images/mft-overview-layers.png)

*The model: six questions, and the guide for each*

## The model in one idea

Think of a transfer as a stack. Each layer does one job and relies on the layers below it. A login cannot happen until the two sides have connected. A file cannot be written until the login has worked.

Two rules follow, and they explain most of this subject:

1. **A fault shows up at its own layer or above it, never below.** If the login worked, stop looking at the firewall for the login. FTP is the one exception to remember, because [it opens a second connection](ftp-rfc959.md#two-connections-not-one) for every listing and file, and so asks question 1 again.
2. **A success only speaks for its own layer.** The network can deliver every byte of a file that nobody can read.

“Managed” is the part that software such as Cerberus adds around the stack: accounts, schedules, rules, logs and alerts. The guide to [scheduling and event rules](scheduling-event-rules.md) covers the part that decides when a transfer starts and what follows it. Those tools can only act on what the layers report, so it pays to know what the reports mean.

## Follow one file

A nightly job sends an invoice table from an IBM i to a transfer server, and a partner collects it the next morning. The names are invented, but the steps are typical.

![A: IBM i exports the table as UTF-8. B: the job connects, checks the host key and logs in with its own key. C: it sends the file by SFTP as invoices.csv.part. D: the server writes and closes the file, which is then renamed to invoices.csv. E: a folder scan finds the final name. F: the partner downloads it in a browser.](images/mft-overview-journey.png)

*Six steps, and the guide that explains each one*

| Step | What could go wrong | What prevents it |
| --- | --- | --- |
| A. Export | EBCDIC is sent as it is, and the partner sees nonsense | [Name the encoding](document-encoding.md#sending-from-ibm-i) in the export command |
| B. Connect | The server was rebuilt, its host key changed, and the job stops | [Back up the host key](ssh.md#host-keys-is-this-the-right-server), and warn clients before changing it |
| C. Send | The line drops half way | [Send to a temporary name](sftp.md#when-a-connection-drops) |
| D. Save | Another program has the file open, and the rename fails | [A short retry](windows-calls.md#share-modes-are-not-permissions), because this kind of failure passes |
| E. Notice | The scan picks up a file that is still arriving | [Skip temporary names](windows-calls.md#finding-new-files) in the scan, and [move each file once it is handled](scheduling-event-rules.md#using-both-the-scan-and-the-rule) |
| F. Collect | The partner’s script saves a login page as `invoices.csv` | [Check the status and the content type](http.md#headers-that-matter) |

If the job had to use FTPS instead of SFTP, only B and C would change. That is the value of the stack: you can swap one layer and leave the rest alone. The catch is that [FTP can convert text on the way and SFTP does not](ftp-vs-sftp.md#what-happens-to-the-files-contents), so changing step C can break step A.

## The same ideas, in different words

The guides describe different technologies, but a few ideas return in each. Learn the idea once and the rest is vocabulary.

| Idea | FTP | SFTP | HTTP | Windows |
| --- | --- | --- | --- | --- |
| “I am finished” | The data connection closes, then 226 | `CLOSE`, answered `OK` | The promised length arrives, with a 2xx status | `CloseHandle` |
| “Try again later” | A code starting with 4 | No such code | Usually 503 or 429 | Error 32 |
| “Do not bother” | A code starting with 5 | Codes 2 and 3 | Most codes starting with 4 | Error 5 |
| Carry on from the middle | `REST` | Every request states its position | `Range` | Reads and writes can start anywhere |
| Protection on the network | None, or TLS with FTPS | SSH | TLS with HTTPS | Not its job |

The second and third rows deserve care. **4 means “retry” in FTP and “your mistake” in HTTP.** A retry rule copied from one to the other does the wrong thing.

## What “success” really means

The hardest MFT problems do not look like failures. They are jobs that reported success and delivered something wrong. Each layer told the truth about its own part.

![SSH reports a login, but nothing has been sent yet. SFTP or FTP reports OK to CLOSE or 226, but the sender may have sent half a file or the wrong text. Windows reports the file closed, but it may still have a temporary name or be lost in a power cut. The file opens and reads, but only a person or a check can say the content is right.](images/mft-overview-success.png)

*What each layer reports, and what it leaves out*

Four habits close most of these gaps. They come up again and again in the guides:

- **Upload, then rename.** The final name appears only when the file is whole.
- **Convert once, where the encoding is known.** For IBM i data, that is on the IBM i.
- **Retry by kind.** Wait and retry when something is busy. Raise an alert when something is refused.
- **Check the result, not the report.** Compare the size, and for a new job compare a real file.

## When something breaks

Start with the symptom, find its layer, and open that guide. Most have a “Reading a failure” section near the end.

![Cannot connect or a listing hangs: layer 1, FTP guide. Server not trusted: layer 2, SSH guide. Login refused: layer 3, SSH guide. A code such as 550, 4 or 403: layer 4, the FTP, SFTP or HTTP guide. Half a file or in use: layer 5, Windows calls guide. Arrived but reads as nonsense: layer 6, Document encoding guide.](images/mft-overview-faults.png)

*From symptom to layer to guide*

Two questions narrow it down before you open anything:

- **Which protocol is it?** The same complaint has [different causes in FTP and SFTP](ftp-vs-sftp.md#reading-a-failure). The port usually settles it: 22 is SFTP, 21 or 990 is the FTP family, 443 is HTTPS.
- **What was the last thing that worked?** The fault is in the next step up.

If nothing ran at all, there is no layer to look at. No connection, no error and no file usually means that [the schedule or the rule never started](scheduling-event-rules.md#reading-a-failure).

## Where each system fits

| System | Its place in the model |
| --- | --- |
| Cerberus | The transfer server. It answers questions 1 to 4 for each client, then asks Windows to deal with question 5 |
| Windows | Question 5: whether a file can be opened, shared, renamed and trusted to be on disk |
| IBM i | Either end of the journey. It can be a client or a server, and it owns question 6 for its own data |
| Db2 | The source or the destination of the data. It usually stays outside the transfer, because a table is exported first. The exceptions are FTP, which can read a table from its library, and SQL that [calls a web service](http.md) |
| DataPower | A gateway between two transfers. Each side has its own connection, login and protocol, so [a fault on one side can look like a fault on the other](http.md#proxies-the-machines-in-between) |

No layer from 1 to 5 looks at what the bytes mean, unless FTP is asked to convert text. That is why question 6 is so often nobody’s job, and why it is worth making it yours.

## What to read next

If you are new to this, read in this order. Each guide takes about 15 minutes.

1. [FTP](ftp-rfc959.md). The oldest protocol, and the one that shows all the moving parts.
2. [SSH](ssh.md), then [SFTP](sftp.md). SFTP runs inside SSH, so the order matters.
3. [FTP and SFTP compared](ftp-vs-sftp.md). It fixes the first three in memory.
4. [Document encoding](document-encoding.md). Read it earlier if you work with IBM i.
5. [Windows calls](windows-calls.md). What happens after the bytes arrive.
6. [Scheduling and event rules](scheduling-event-rules.md). What starts each transfer, and what notices when none starts.
7. [HTTP](http.md). Browser transfers, APIs and gateways.

If you have only an hour, read SSH, SFTP and Document encoding, in that order.

### What the guides do not cover yet

The model has room for more. These subjects belong to MFT and have no guide here: file encryption such as PGP, partner protocols such as AS2, and audit and retention.

## Sources

This overview adds no new research. Its facts come from the eight guides linked above, and each of them lists its own sources.
