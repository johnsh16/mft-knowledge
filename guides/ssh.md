# SSH: how the RFCs fit together

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> SSH builds one encrypted connection, proves who is at each end, and then carries several independent conversations inside it. SFTP is one of those conversations.
>
> - **MFT:** Most SFTP connection and login problems are really SSH problems. Knowing the order of the steps tells you which side to look at, and which key to ask for, before anyone changes a setting.
> - **IBM i:** SFTP and SSH come from the OpenSSH product, 5733-SC1. Key logins depend on [the user’s home directory and its permissions](https://www.ibm.com/support/pages/configuring-ibm-i-sshd-server-use-public-key-authentication). System updates matter too: [the July 2019 fixes moved OpenSSH from 6.9 to 8.0](https://ibm.com/support/pages/issues-after-applying-openssh-ptfs-ibm-i), which could stop older clients and servers from connecting.
> - **Db2:** Nothing in SSH is specific to Db2. A table is exported to a file first, and SSH protects that file on the way.
> - **DataPower:** When DataPower is the client, an [SSH client profile](https://www.ibm.com/docs/en/SS9H2Y_10.5.x/admin/sshclientprofile_creating.html) holds the choices described here: key or password, the algorithm lists, known hosts, and whether an unknown host key is refused.

![DataPower, as the client, holds the user private key and a list of known host public keys. IBM i, as the server, holds the user public key in authorized_keys and its own host private key. The user key proves the user and the host key proves the server.](images/ssh-ibm-keys.png)

*Which key belongs on which system*

## What SSH is

SSH, the Secure Shell, was created to replace remote login tools that sent passwords as readable text. It is now used for remote command lines, file transfer and tunnelling other traffic. It listens on TCP port 22.

No single RFC defines it. The IETF published the core as a set of five documents in January 2006, and later RFCs replace the parts that have aged, mostly the cryptography.

| Document | What it covers |
| --- | --- |
| [RFC 4250](https://www.rfc-editor.org/info/rfc4250) | The assigned numbers and names |
| [RFC 4251](https://www.rfc-editor.org/rfc/rfc4251.html) | The architecture: how the pieces fit, and the trust model |
| [RFC 4252](https://www.rfc-editor.org/rfc/rfc4252.html) | Authentication: how a user logs in |
| [RFC 4253](https://www.rfc-editor.org/rfc/rfc4253.html) | Transport: encryption, integrity and the server’s identity |
| [RFC 4254](https://www.rfc-editor.org/rfc/rfc4254.html) | Connection: channels, commands and forwarding |

Anyone reading them for the first time should start with RFC 4251, which is short and explains the vocabulary. RFC 4253 is the longest and holds most of the detail that matters when a connection fails.

The file transfer protocol SFTP is not in this list. It runs on top of SSH, but it was never published as an RFC. [Its own guide](sftp.md) covers it.

## Three layers

SSH is three protocols, each with one job. The transport protocol makes the link private and identifies the server. The authentication protocol identifies the user. The connection protocol shares the link between several uses.

![SFTP, shells and port forwarding sit on the SSH connection protocol (RFC 4254), then authentication (RFC 4252), then transport (RFC 4253), then TCP port 22.](images/ssh-layers.png)

*The SSH protocol stack*

The order matters. The server proves itself first, so a user never sends a password to an unverified machine unless they ignore the warning. The connection protocol starts only after the login succeeds, so an unknown user cannot open a channel.

The layers are also separate in practice. A new cipher changes only the transport protocol, and a new login method changes only the authentication protocol. This is how a 2006 design has survived: the outline is the same, and the parts have been swapped.

Two naming rules help when reading logs. Standard algorithms have plain names, such as `aes256-ctr`. Names with an at sign, such as `posix-rename@openssh.com`, were defined by whoever owns that domain, without needing IETF approval.

## Opening a connection

Every SSH connection goes through the same four stages: greet, agree keys, log in, start work. The diagram follows a client that logs in with a key and starts SFTP.

![Client and server exchange version lines, agree algorithms and keys, switch to encryption, then the user logs in and opens a channel for SFTP.](images/ssh-connection.png)

*An SSH connection up to the start of SFTP, using a key login*

**Greet.** Each side sends one line of text with its protocol version and software name. A plain TCP tool can show the server’s line, which is a handy way to confirm that an SSH server is really listening.

**Agree keys.** Both sides list the algorithms they support, then run a key exchange. This is a calculation that gives both sides the same secret without ever sending it. The server signs the result with its host key, and the client checks the signature. Then both switch to encryption.

**Log in.** The user’s name and proof travel inside the encrypted link. Someone watching the network cannot see who is logging in.

**Start work.** The client opens a channel and says what it is for. For SFTP, it asks for the subsystem named `sftp`.

The first key exchange also produces a value called the session identifier. It stays the same for the life of the connection, even when the keys change, and key logins are tied to it.

## Host keys: is this the right server?

Encryption alone does not help if the client is talking to an impostor. SSH solves this with a host key: a key pair that belongs to the server. During the key exchange the server signs a value that both sides have just calculated. Only the holder of the private key can produce that signature.

This proves the server holds the key. It does not prove that the key belongs to the server you meant to reach. RFC 4251 describes two ways to close that gap:

- **A local list.** The client keeps a record of each host name and its public key. OpenSSH calls this file `known_hosts`.
- **A certification authority.** A trusted party signs host keys, and the client needs only that party’s key.

Most SFTP clients use the first. On the first connection the client shows a fingerprint, which is a short hash of the key, and asks whether to trust it. The safe answer comes from checking the fingerprint through another route, such as a phone call or a signed email. In practice many people just accept, so the first connection is the weakest moment.

After that, the client compares the key every time. If it changes, the client warns loudly or refuses to connect. There are two possible reasons: someone replaced the server’s key, or someone is intercepting the connection. The client cannot tell which.

This makes the host key something to plan around:

- Back it up with the server. A rebuilt server with a new key breaks every automated client that checks it.
- Tell clients before changing it, and send the new fingerprint through a trusted route.
- Never tell a client to switch checking off. RFC 4251 marks skipping the check as not recommended, because it removes the protection against interception.

## User authentication: who is logging in?

By this point the connection is encrypted and the server is known. The client now names a user and a method. The server answers with success, or with failure and a list of the methods that may still work.

| Method | How it works | Where it is defined |
| --- | --- | --- |
| `publickey` | The client signs a message with its private key | RFC 4252, required in every implementation |
| `password` | The client sends the password inside the encrypted connection | RFC 4252 |
| `keyboard-interactive` | The server asks questions and the user answers, which suits one-time codes | RFC 4256 |
| `hostbased` | The client’s machine vouches for the user | RFC 4252, rarely used |
| `none` | Asks for access with no proof, usually to learn which methods are allowed | RFC 4252 |

### How a key login works

The server holds the user’s **public** key, and the user keeps the **private** key. The login has two steps. First the client asks whether a given public key would be accepted. If the server says yes, the client sends a signature made with the private key.

The signature covers the user name, the key and the session identifier, which is unique to this connection. A signature captured from one session is therefore useless in another. The private key never leaves the client.

This explains a common mistake. When setting up a client, the file they should send you is the public key. If someone sends a private key, treat it as exposed and ask for a new pair.

### Partial success

A server can demand more than one method. After the first succeeds, it replies with failure, a “partial success” flag and the list of what is still required. In a log this can look like a failed login followed by a good one, when it is really one login in two steps.

### Limits

RFC 4252 recommends that the server drop a connection that has not logged in within 10 minutes, and allow at most 20 failed attempts. Many servers are stricter. A client holding many keys can use up its attempts by offering each in turn, and be refused before it reaches the right one.

## Channels: many uses of one link

After login, all work happens in channels. A channel is a numbered two-way stream inside the connection, and either side can open one. A client can run two file transfers and a command line at once with a single login.

![One encrypted SSH connection between client and server holds three channels: two SFTP transfers and a shell.](images/ssh-channels.png)

*Three channels sharing one connection*

### What a channel can do

A **session** channel runs something on the server. The client opens it and then sends one request:

- `shell` starts the user’s normal command line.
- `exec` runs one given command.
- `subsystem` starts a named service. SFTP uses this one.

Other channel types carry **forwarded ports**. The client can ask the server to connect to a third machine and pass the traffic along. This is useful for administrators and risky on a file transfer server, since it can give an outside user a path into the internal network. A server meant only for files should refuse shell, exec and forwarding.

### Flow control

Each channel has a window: the number of bytes the receiver is ready to accept. The sender subtracts what it sends and must stop at zero until the receiver grants more. One slow channel therefore cannot fill the memory of the other side or block its neighbours.

The window also limits speed over long distances. If it is 2 MB and a round trip takes 100 ms, the sender can move at most 2 MB in each round trip, or about 20 MB a second. The network may be capable of far more. Software with a small fixed window is a common reason for slow transfers to distant sites.

### Ending

A side that has finished sending says EOF, and the other direction stays open. The channel ends when both sides have sent a close message. A program that ran in the channel can also report its exit status, where zero usually means success. That is how a script learns whether a remote command worked.

## Algorithms: the part that ages

SSH names each kind of algorithm separately, so any one can be replaced without touching the rest. Early in the connection each side sends lists of what it supports, best first. For ciphers and integrity checks, the choice is the first entry on the **client’s** list that the server also has. Key exchange follows nearly the same rule. If any category has no match, the connection ends there.

| Category | What it does | Avoid | Prefer |
| --- | --- | --- | --- |
| Key exchange | Agrees a shared secret | `diffie-hellman-group1-sha1` | `curve25519-sha256`, `diffie-hellman-group14-sha256` or larger groups |
| Host key | Signs for the server | `ssh-dss`, and `ssh-rsa` with SHA-1 | `ssh-ed25519`, `rsa-sha2-256`, `rsa-sha2-512` |
| Cipher | Encrypts the data | `3des-cbc` | AES-GCM, AES-CTR, ChaCha20-Poly1305 |
| Integrity (MAC) | Detects tampering | `hmac-md5` | `hmac-sha2-256`, `hmac-sha2-512` |

### The 2006 list is out of date

RFC 4253 required some algorithms that are now considered weak, including `diffie-hellman-group1-sha1`, `3des-cbc` and `ssh-dss`. Following the original RFC to the letter would produce an insecure server. [RFC 9142](https://www.rfc-editor.org/rfc/rfc9142.html), from January 2022, corrects the key exchange advice. It makes `diffie-hellman-group14-sha256` mandatory, recommends `curve25519-sha256`, and says `diffie-hellman-group1-sha1` should not be used.

RSA needs a careful reading. The name `ssh-rsa` can mean a type of key or a way of signing with SHA-1. The key type is still fine at a sensible size. The SHA-1 signature is the weak part, and [RFC 8332](https://www.rfc-editor.org/rfc/rfc8332.txt) lets the same key sign with SHA-256 or SHA-512 instead. So “RSA is disabled” often means that the signature method needs changing, not the key.

### Quantum-resistant key exchange

Traffic recorded today could be decrypted later if large quantum computers arrive. The response is a hybrid key exchange, which combines a traditional method with a newer one, so that both would have to be broken. [RFC 10042](https://www.rfc-editor.org/info/rfc10042/), published in August 2026, describes this for SSH using ML-KEM. It is informational and not a required part of the standard.

### The packet itself

After the first key exchange, everything travels in packets with the same layout: a length, a padding length, the content, random padding and an integrity code. The padding hides the exact size of the content. Implementations must accept packets of at least 35,000 bytes in total.

Keys do not last forever. RFC 4253 recommends a fresh key exchange after every gigabyte or every hour, whichever comes first. It happens inside the live connection. If a large transfer always fails after about the same amount of data or time, a faulty re-key is one thing to check.

### Terrapin: a flaw in the handshake

In December 2023 researchers published [the Terrapin attack](https://arxiv.org/html/2312.12422v2). Someone able to alter the traffic could remove messages at the start of the encrypted part without either side noticing. That could switch off optional protections. The fix is called strict key exchange, and it works only when both client and server support it.

## Looking after user keys

The RFCs say how a key is used, not how to manage it. These habits are common practice.

- **Use one key pair per client system.** If a machine is lost or a contract ends, one key can be removed without disturbing anyone else.
- **Protect the private key with a passphrase where a person uses it.** An automated job usually cannot type one, so its key file needs tight file permissions instead.
- **Label every key.** An SSH public key carries no expiry date and only a free-text comment. Without a record of who owns it, nobody will dare to remove it later.
- **Replace keys by overlap.** Add the new key, let the client switch, confirm it in the log, then remove the old one.

### Key file formats

The same key can be written in several formats, and a mix-up looks like a broken key:

| Format | How it starts | Where it comes from |
| --- | --- | --- |
| OpenSSH public key | `ssh-ed25519 AAAA...` or `ssh-rsa AAAA...` on one line | OpenSSH, most servers |
| RFC 4716 public key | `---- BEGIN SSH2 PUBLIC KEY ----` | PuTTY’s save button, older commercial products |
| PuTTY private key | `PuTTY-User-Key-File` | PuTTY and WinSCP |
| OpenSSH private key | `-----BEGIN OPENSSH PRIVATE KEY-----` | OpenSSH |

The last two are private keys and should never be sent to anyone. Email is another common source of damage: it can wrap a long public key across lines, and the server then rejects it. Send keys as attachments.

## Following a real connection

The OpenSSH client can narrate the whole process. This is a shortened example of `sftp -v` output, with invented names and addresses:

```
Connecting to sftp.example.com [192.0.2.20] port 22.
Connection established.
Remote protocol version 2.0, remote software version ExampleServer
kex: algorithm: curve25519-sha256
kex: host key algorithm: ssh-ed25519
Server host key: ssh-ed25519 SHA256:(fingerprint)
Host 'sftp.example.com' is known and matches the ED25519 host key.
Authentications that can continue: publickey,password
Offering public key: id_ed25519
Server accepts key: id_ed25519
Authenticated to sftp.example.com using "publickey".
Sending subsystem: sftp
```

The stages match the earlier diagram. The first three lines are the greeting. The two `kex` lines show which algorithms won. Then the host key is compared with the saved copy, and the line says it matches.

“Authentications that can continue” is the server’s reply to the `none` request. It is not an error, though it is often read as one. It lists the methods the server will accept, which is the first thing to check when a login fails. If `publickey` is missing from that list, no key will ever work for that user.

The two lines after it show the two-step key login: the client offers a key, and the server says it would accept it. If the output stops at “Offering public key” and moves on to the next key or to a password, the server does not recognise that key for that user.

The last line is where SSH hands over to SFTP. Anything that fails after it is a file transfer problem, not a connection problem.

## SSH and TLS

Both protocols encrypt a connection, and people often ask why SFTP has no certificate. The two grew up separately and answer the trust question in different ways:

|  | SSH | TLS (used by HTTPS and FTPS) |
| --- | --- | --- |
| How the server is trusted | Usually by a remembered key | By a certificate from a known authority |
| First connection | The user must check a fingerprint | Checked automatically |
| Expiry | Keys do not expire by themselves | Certificates do, and must be renewed |
| User login | Part of the protocol | Usually left to the application |
| Several streams in one connection | Yes, channels | No, left to protocols such as HTTP/2 |

Renewing the TLS certificate on a server therefore has no effect on SFTP clients, unless the same key is also used as the SSH host key. Replacing the host key affects SFTP clients and not the website.

## What this means on a Cerberus server

Cerberus uses SSH for its SFTP listener, on [port 22 by default](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm). The same listener can also accept SCP, an older way to copy files over SSH, if that option is ticked.

- **Host keys.** Cerberus can hold [several types at once](https://www.cerberusftp.com/blog/multiple-host-keys-in-ssh/): RSA, DSA, ECDSA, Ed25519 and Ed448. Keys are created under Server Manager > Security > General, and switched on or off under Server Manager > Protocols > SSH SFTP. Adding an Ed25519 key beside an existing RSA key lets newer clients move without breaking older ones.
- **User keys.** Each user can be set to [password only, key only, or both](https://www.cerberusftp.com/features/transfer-security/ssh-sftp-public-key-authentication/). Password only is the default. One user can have several keys, which suits a client with more than one machine.
- **One-time codes.** Since [version 2024.1](https://www.cerberusftp.com/releasenotes/), two-factor login works for SFTP passwords. It rarely suits an automated client, which has nobody to type the code.
- **Terrapin.** Strict key exchange was also added in 2024.1.
- **Algorithms.** Cerberus advises [avoiding SHA-1 key exchange, `3des-cbc` and `hmac-md5`](https://support.cerberusftp.com/hc/en-us/articles/360000499020-How-can-I-make-Cerberus-FTP-Server-secure-). Since 2026.1 the settings page lists algorithms from most to least secure.

Before switching off an old algorithm, find out which clients still use it. Removing it will look to them like the server has stopped working. Its public pages do not mention quantum-resistant key exchange, so check the settings page for what a given version offers.

### Reading a failure

The stage at which a connection fails says most about the cause:

![TCP: a timeout or refusal points to the firewall, the port or a stopped service. Greeting: closing at once points to a blocked address, a connection limit, or something that is not an SSH server. Algorithms: no matching method means one side switched off what the other has. Host key: a changed identification means the key was replaced or the connection intercepted. Login: permission denied means a wrong user or key, or a second step still required. Channel: SFTP not starting means it is not allowed for this user, or the server does not offer it.](images/ssh-failure-ladder.png)

*The six stages of a connection, and what a failure at each one means*

The OpenSSH client shows every stage. Running `sftp -v user@host` prints each step as it happens, and `-vvv` adds the full algorithm lists. Ask a client for that output before guessing.

## Sources

- [RFC 4251, architecture](https://www.rfc-editor.org/rfc/rfc4251.html), [RFC 4252, authentication](https://www.rfc-editor.org/rfc/rfc4252.html), [RFC 4253, transport](https://www.rfc-editor.org/rfc/rfc4253.html) and [RFC 4254, connection](https://www.rfc-editor.org/rfc/rfc4254.html)
- [RFC 9142, key exchange recommendations](https://www.rfc-editor.org/rfc/rfc9142.html)
- [RFC 10042, hybrid key exchange with ML-KEM](https://www.rfc-editor.org/info/rfc10042/)
- [IETF SSH maintenance group](https://datatracker.ietf.org/wg/sshm/documents/), for work in progress
- Cerberus: [listener settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/ServerManagement/ListenerSettings.htm), [host keys](https://www.cerberusftp.com/blog/multiple-host-keys-in-ssh/), [user keys](https://www.cerberusftp.com/features/transfer-security/ssh-sftp-public-key-authentication/), [security advice](https://support.cerberusftp.com/hc/en-us/articles/360000499020-How-can-I-make-Cerberus-FTP-Server-secure-) and [release notes](https://www.cerberusftp.com/releasenotes/)
