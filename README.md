# MFT knowledge

Short guides to the protocols and ideas behind managed file transfer (MFT). Each one takes
about 15 minutes to read, has diagrams, and lists its sources. The protocol guides end with
what the topic means on a Cerberus FTP Server.

## Guides

| Guide | What it covers |
| --- | --- |
| [FTP](guides/ftp-rfc959.md) | RFC 959: two connections, active and passive mode, transfer types, FTPS |
| [SSH](guides/ssh.md) | RFCs 4250 to 4254: host keys, login, channels, algorithms |
| [SFTP](guides/sftp.md) | File transfer inside SSH. It has no RFC, so the guide follows the expired drafts |
| [HTTP](guides/http.md) | RFCs 9110 to 9114: requests, status codes, caching, HTTP/1.1 to HTTP/3 |
| [Document encoding](guides/document-encoding.md) | ASCII to UTF-8, EBCDIC and CCSIDs on IBM i, and fixing garbled files |

Read SSH before SFTP, because SFTP runs inside it. The others stand alone.

## Adding a guide

1. Put the text in `guides/`, in a file named after the topic, such as `guides/ssh.md`.
2. Put its images in `guides/images/`, with the topic at the start of each name, such as
   `ssh-layers.png`.
3. Add a row to the table above.

This repository is public. Leave out server names, addresses, user names and anything else
that describes a real system.
