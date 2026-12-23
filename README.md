# MFT knowledge

Short guides to the protocols and ideas behind managed file transfer (MFT). Most take
about 15 minutes to read. All have diagrams and sources. Each opens with a TL;DR: why the
topic is worth learning for MFT, and where it touches IBM i, Db2 and IBM DataPower. The protocol
guides end with what the topic means on a Cerberus FTP Server.

## Guides

| Guide | HTML | What it covers |
| --- | --- | --- |
| [**Start here:** MFT overview](guides/mft-overview.md) | [HTML](guides/mft-overview.html) | How the other guides fit together: six questions behind every transfer, one file followed end to end, and where to look when it fails |
| [FTP](guides/ftp-rfc959.md) | [HTML](guides/ftp-rfc959.html) | RFC 959: two connections, active and passive mode, transfer types, FTPS |
| [SSH](guides/ssh.md) | [HTML](guides/ssh.html) | RFCs 4250 to 4254: host keys, login, channels, algorithms |
| [SFTP](guides/sftp.md) | [HTML](guides/sftp.html) | File transfer inside SSH. It has no RFC, so the guide follows the expired drafts |
| [FTP and SFTP compared](guides/ftp-vs-sftp.md) | [HTML](guides/ftp-vs-sftp.html) | What differs, FTPS included: ports, encryption, text conversion, errors, speed, and moving from one to the other |
| [HTTP](guides/http.md) | [HTML](guides/http.html) | RFCs 9110 to 9114: requests, status codes, caching, HTTP/1.1 to HTTP/3 |
| [Windows calls](guides/windows-calls.md) | [HTML](guides/windows-calls.html) | How a transfer server uses Windows: opening, locking, renaming and finding files, sockets, accounts, Process Monitor |
| [Scheduling and event rules](guides/scheduling-event-rules.md) | [HTML](guides/scheduling-event-rules.html) | What starts a transfer: intervals, missed and late runs, clock changes, conditions and actions, folder scans, chains, and noticing a file that never came |
| [Document encoding](guides/document-encoding.md) | [HTML](guides/document-encoding.html) | ASCII to UTF-8, EBCDIC and CCSIDs on IBM i, and fixing garbled files |

Start with the overview if the subject is new. Read SSH before SFTP, because SFTP runs inside it. The others stand alone.

Each guide has a Markdown version, for reading on GitHub, and an HTML version, for reading
in a browser, emailing or printing. GitHub shows HTML files as code, so download the file
and open it. Each page is complete in one file, images included.

## Adding a guide

1. Put the text in `guides/`, in a file named after the topic, such as `guides/ssh.md`.
2. Open it with a TL;DR, as a quotation in the same form as the other guides: the point of the
   topic, then a line each for MFT, IBM i, Db2 and DataPower. Say so if one does not apply.
3. Put its images in `guides/images/`, with the topic at the start of each name, such as
   `ssh-layers.png`.
4. Build the HTML version with the commands below. Do the same after changing a guide. Edit
   only the Markdown, because the next build replaces the HTML.
5. Add a row to the table above.

```
pip install markdown==3.11.4
python build_html.py
```

This repository is public. Leave out server names, addresses, user names and anything else
that describes a real system.
