# Document encoding guide

22 December 2026, updated 23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> A text file is only bytes, and an encoding is the rule that says which character each byte means. Nearly every garbled file comes from writing with one rule and reading with another. Use UTF-8 for anything new.
>
> - **MFT:** A transfer can succeed and still deliver nonsense, and the MFT team gets the call. This guide lets you name the cause from the look of the damage.
> - **IBM i:** This is where it matters most. IBM i usually stores text as EBCDIC, and tags it with a number, the CCSID. Know exactly where a file changes from EBCDIC, and do it once.
> - **Db2:** Every column has its own CCSID, and Db2 converts between them for you. A column tagged 65535 is never converted, and reaches other systems as hexadecimal.
> - **DataPower:** Do not expect it to convert by itself. One IBM support question describes [an EBCDIC reply that reached DataPower unconverted](https://www.ibm.com/support/pages/node/217081). It can [transform binary data to XML](https://www.ibm.com/support/pages/getting-started-websphere-transformation-extender-design-studio-datapower), but someone has to build that map.

![Best is on IBM i, where every column has a tag and CPYTOIMPF names the target. Second is DataPower, with a transform that must be told the code page and layout. Worst is the receiver, who has only bytes and must guess.](images/encoding-where-convert.png)

*Where to convert a file on its way out*

## Bytes, characters and encodings

Three terms cover most of the subject:

- A **character set** is a list of characters, each with a number. In Unicode, `A` is number 65, written U+0041.
- An **encoding** turns those numbers into bytes. The same character can become different bytes in different encodings.
- A **code page** is the older idea of doing both in one table of 256 entries, one byte per character. IBM numbers its tables, and Windows does too.

The word `José` shows why it matters:

![Windows-1252: 4A 6F 73 E9, 4 bytes. UTF-8: 4A 6F 73 C3 A9, 5 bytes. UTF-16 big endian: 00 4A 00 6F 00 73 00 E9, 8 bytes. EBCDIC code page 37: D1 96 A2 51, 4 bytes.](images/encoding-jose-bytes.png)

*The word José in four encodings*

The first two agree on the plain letters and differ only on `é`. That is why encoding faults often hide until the first accented name arrives. EBCDIC shares nothing with the others, so there the whole file looks wrong at once.

A plain text file usually carries no label saying which encoding it uses. The reader has to be told, or has to guess.

## The legacy RFCs, in brief

The internet standards went from ASCII only, through a long list of regional tables, to UTF-8 everywhere. Six documents tell the story:

| Document | Year | What it settled |
| --- | --- | --- |
| [RFC 20](https://www.rfc-editor.org/rfc/rfc0020) | 1969 | Text between hosts is 7-bit ASCII in an 8-bit byte, with the top bit always 0 |
| [RFC 183](https://www.rfc-editor.org/rfc/rfc183.html) | 1971 | A proposed EBCDIC to ASCII mapping. Only 85 of the 94 printable ASCII characters had a direct EBCDIC match |
| [RFC 1345](https://www.rfc-editor.org/subjects/character-sets/) | 1992 | A catalogue of the many character sets then in use |
| [RFC 2277](https://www.rfc-editor.org/rfc/rfc2277) | 1998 | IETF policy: protocols must say which character set they use, and must be able to use UTF-8 |
| [RFC 3629](https://www.rfc-editor.org/rfc/rfc3629) | 2003 | The current definition of UTF-8, now an Internet Standard |
| [RFC 5198](https://datatracker.ietf.org/doc/html/rfc5198.html) | 2008 | Network text is UTF-8 with CRLF line endings and no byte order mark |

Two leftovers still matter. The unused top bit in RFC 20 is the space that every later 8-bit code page, and UTF-8 itself, was built in. And punctuation, which gave RFC 183 its trouble, is still what moves around between EBCDIC code pages.

FTP has its own text types from the same era, including one for EBCDIC. The [FTP guide](ftp-rfc959.md) covers those.

## Modern encodings

Five families cover almost every file you will meet. The CCSID column is IBM’s number for each one, explained in the next section.

| Encoding | Bytes per character | CCSID on IBM i | Where you meet it |
| --- | --- | --- | --- |
| UTF-8 | 1 to 4 | 1208 | The web, JSON, Linux, most new files |
| UTF-16 | 2 or 4 | 1200 (big endian) | Inside Windows, Java and some database columns |
| Windows-1252 | 1 | 1252 | Older Windows files, often labelled “ANSI” |
| ISO 8859-1 (Latin-1) | 1 | 819 | Older Unix files, and the usual “ASCII” on IBM i |
| EBCDIC | 1 for Western languages | 37, 1140, 500, 273 and others | IBM i and IBM Z |

### UTF-8

UTF-8 is the default choice. W3Techs counts it on [99.1% of websites](https://w3techs.com/technologies/overview/character_encoding) as of December 2026. JSON passed between systems [must be UTF-8](https://www.rfc-editor.org/rfc/rfc8259), and the web’s [Encoding Standard](https://encoding.spec.whatwg.org/) requires it for new formats.

The number of bytes depends on the character:

| Characters | Bytes | Pattern |
| --- | --- | --- |
| U+0000 to U+007F, plain ASCII | 1 | `0xxxxxxx` |
| U+0080 to U+07FF, such as `é` | 2 | `110xxxxx 10xxxxxx` |
| U+0800 to U+FFFF, such as `€` | 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| U+10000 to U+10FFFF, such as emoji | 4 | `11110xxx`, then three of `10xxxxxx` |

Two useful properties follow. Any pure ASCII file is already valid UTF-8, so it needs no conversion. And random or wrongly encoded bytes rarely fit the pattern, so a strict reader can reject a bad file instead of quietly garbling it.

The cost is that characters and bytes are no longer the same count. `José` is four characters and five bytes, which matters for fixed-width layouts and column sizes.

### UTF-16

UTF-16 uses two bytes for most characters and [a pair of two-byte units](https://www.rfc-editor.org/rfc/rfc2781) for the rest. Byte order matters: `A` is `00 41` in big endian and `41 00` in little endian. In a hex view, plain English text in UTF-16 has a zero in every other byte.

Windows PowerShell 5.1 writes UTF-16 little endian by default when you use `>` or `Out-File`. Add `-Encoding utf8` if the file is going to another system.

### Windows-1252 and Latin-1

These two are the same except for the bytes `80` to `9F`. Windows-1252 puts printable characters there, including `€` and curly quotes. Latin-1 has control codes.

Labels are unreliable here. Browsers treat the labels “latin1” and “ascii” [as Windows-1252](https://encoding.spec.whatwg.org/). If a file marked Latin-1 has curly quotes in it, it is really Windows-1252.

### The byte order mark

A byte order mark (BOM) is the character U+FEFF at the very start of a file. It is `EF BB BF` in UTF-8, `FE FF` in big-endian UTF-16 and `FF FE` in little-endian.

UTF-16 files need it unless the byte order is agreed. In UTF-8 it is optional and causes most of the trouble. Excel uses it to recognise a UTF-8 CSV, but many parsers read it as part of the first column name. PowerShell 5.1 adds one with `-Encoding utf8`. Agree with the receiver whether they want it.

## EBCDIC on a modern IBM i

EBCDIC is not a leftover on IBM i. It is the native text encoding of a system IBM still develops, and it works beside UTF-8 on the same machine. Problems start when text leaves, or when a file carries the wrong label.

### What EBCDIC is

EBCDIC stands for Extended Binary Coded Decimal Interchange Code. IBM devised it in [1963 and 1964](https://en.wikipedia.org/wiki/EBCDIC) for the System/360 mainframe, and IBM’s midrange line, which became IBM i, uses it too. It is an 8-bit code with a layout unrelated to ASCII:

| Character | EBCDIC (37) | ASCII and UTF-8 |
| --- | --- | --- |
| Space | `40` | `20` |
| `0` to `9` | `F0` to `F9` | `30` to `39` |
| `A` to `I` | `C1` to `C9` | `41` to `49` |
| `J` to `R` | `D1` to `D9` | `4A` to `52` |
| `S` to `Z` | `E2` to `E9` | `53` to `5A` |
| `a` to `i` | `81` to `89` | `61` to `69` |

Three differences reach programs and reports:

- **The alphabet has gaps.** `J` does not follow `I`, so code that steps through letters by adding one breaks.
- **The sort order differs.** EBCDIC puts lowercase first, then uppercase, then digits. ASCII is the exact reverse. A file sorted on IBM i can look unsorted to a Windows program.
- **The space is `40`, which is `@` in ASCII.** A run of `@@@@` in a garbled file is padding from an EBCDIC record.

![The bytes C9 D5 E5 D6 C9 C3 C5 read as EBCDIC 37 give INVOICE, read as Windows-1252 give garbled accented letters, and are not valid UTF-8.](images/encoding-three-readings.png)

*One word from an EBCDIC file, read three ways*

The middle case is the dangerous one. Windows-1252 accepts almost any byte, so nothing reports a fault.

### There are many EBCDICs

IBM gives each encoding a number called a **CCSID**, for coded character set identifier. [These](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/nls/rbagsccsidcdepgscharsets.htm) are the ones you are most likely to see:

| CCSID | What it is |
| --- | --- |
| 37 | EBCDIC for the US, Canada, Australia and others |
| 1140 | The same as 37 with `€` added, in place of `¤` |
| 500 | EBCDIC International, used in Belgium, Switzerland and Canada |
| 273, 285, 297 | EBCDIC for Germany and Austria, the UK, and France |
| 819 | Latin-1 |
| 1208 | UTF-8 |
| 1200 | UTF-16, big endian |
| 65535 | No encoding: treat as raw bytes and never convert |

Letters without accents and digits are the same in every Western EBCDIC table. Punctuation is not. Between 37 and 500, exactly seven positions differ, and they include `!`, `|`, `[`, `]` and `^`. If brackets or exclamation marks are wrong but the words are right, one EBCDIC table was mistaken for another.

### Every piece of text has a tag

This is what sets IBM i apart from Windows and Linux. The system stores a CCSID with each database column, each file in the integrated file system (IFS), and each running job. When the tags differ, it can convert automatically.

![Db2 columns and IFS files each carry a CCSID tag. Db2 converts to the job CCSID. PASE and Java programs read files as stored and default to 1208.](images/encoding-ibmi-tags.png)

*Where text lives on IBM i, and which number decides how it is read*

A table column tagged 37 and a column tagged 1208 both look right on the same screen, because Db2 converts each to the job’s CCSID. [UTF-8 has been allowed in the database since V5R3](https://www.ibm.com/docs/ssw_ibm_i_73/nls/rbagsutf8.htm), so a table does not have to be EBCDIC.

The newer half of the system already leans towards UTF-8. Since IBM i 7.4, [PASE](https://www.ibm.com/support/knowledgecenter/en/ssw_ibm_i_74/rzaq9/rzaq9osPASEccsid.htm), the environment that runs Unix programs, defaults to CCSID 1208. [Java does too](https://www.ibm.com/docs/ssw_ibm_i_74/rzaq9/rzaq9osJAVAccsid.htm). Programs there read a file’s bytes as stored, so the tag does not protect them. RPG, CL and 5250 sessions still work in the job’s EBCDIC CCSID.

### CCSID 65535, the usual culprit

65535 means “do not convert”. It is right for binary data and wrong for text. IBM documents it as the [default for the system value `QCCSID`](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/ddp/rbal1apendixqccsid.htm), so many systems still run with it.

It does no visible harm while everyone uses a green screen, because the bytes and the screen are both EBCDIC. The trouble shows when a PC or web program reads the data over ODBC or a data transfer. A 65535 column then arrives [as hexadecimal instead of text](https://www.ibm.com/support/pages/data-transfer-and-ccsid-65535-database-files): `C9D5E5` where you expected `INV`.

The fixes, best first:

1. **Tag the data.** Give the column its real CCSID, usually by creating a new table and copying the rows.
2. **Tag the job.** Set a real CCSID on the user profile with `CHGUSRPRF USRPRF(NAME) CCSID(37)`. This is safer than changing `QCCSID` for everyone.
3. **Convert in the query.** `INTERPRET(col AS CHAR(10) CCSID 37)` [reads raw bytes as EBCDIC](https://www.ibm.com/support/knowledgecenter/en/ssw_ibm_i_73/db2/rbafzscainterpret.htm).
4. **Force it in the client.** Many drivers have a “convert 65535” option. It also converts columns that really are binary, and damages them.

### Tag and content can disagree

The tag on an IFS file is a claim, not a check. Two commands look alike and do opposite things:

| Command | Changes the bytes | Changes the tag | Use it when |
| --- | --- | --- | --- |
| `CHGATR OBJ('/in/a.csv') ATR(*CCSID) VALUE(819)` | No | Yes | The bytes are fine and the tag is wrong |
| `CPY OBJ('/in/a.txt') TOOBJ('/in/b.txt') TOCCSID(1208) DTAFMT(*TEXT)` | Yes, in the copy | Yes, on the copy | The tag is right and you need another encoding |

Using `CHGATR` to “convert” a file only mislabels it. To see the current tag, use option 8 in `WRKLNK`, or `attr a.csv CCSID` in a shell. For a table, `DSPFFD` lists the CCSID of each field.

### Numbers are not text

IBM i tables often store numbers as **packed decimal**, with two digits in a byte. The value 12345 is held as `12 34 5C`. Those bytes are not characters in any encoding.

A character conversion changes them anyway. Run through EBCDIC 37 to Latin-1, `12 34 5C` becomes `12 94 2A`, and the number is lost. Export such tables with a command that writes numbers out as digits, such as `CPYTOIMPF`.

## Moving files between IBM i and Cerberus

Convert the file once, on the IBM i, where the tags are known. Then send it with a method that leaves the bytes alone.

| Method | What happens to the text |
| --- | --- |
| SFTP | [Nothing: binary only, no character conversion](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp) |
| FTP or FTPS, image type (`TYPE I`) | Nothing |
| FTP or FTPS, ASCII type (`TYPE A`) | The IBM i side converts between EBCDIC and its ASCII CCSID, [819 unless changed](https://www.ibm.com/docs/ssw_ibm_i_74/cl/chgftpa.htm) |
| FTP or FTPS with `TYPE C 1208` | The IBM i side [converts to the CCSID you name](https://www.ibm.com/docs/ssw_ibm_i_72/rzaiq/rzaiqtype.htm) |

This is a common trap when a partner moves from FTP to SFTP. The old job depended on FTP converting the text along the way. The new one succeeds, and delivers EBCDIC.

![Exported with STMFCCSID(1208), a table arrives on Cerberus as readable UTF-8. Without it, SFTP delivers the EBCDIC bytes unchanged.](images/encoding-sftp-export.png)

*The same table sent twice, with and without the encoding named*

### Sending from IBM i

This exports a table as a UTF-8 CSV with Windows line endings:

```
CPYTOIMPF FROMFILE(MYLIB/INVOICES) TOSTMF('/out/invoices.csv')
          MBROPT(*REPLACE) STMFCCSID(1208) RCDDLM(*CRLF) DTAFMT(*DLM)
```

- `STMFCCSID` sets the encoding of a new file. If the file already exists, [the number must match its current tag](https://ibm.com/docs/it/ssw_ibm_i_74/cl/cpytoimpf.htm) or the command fails, so delete an old copy tagged 37 first.
- Without `STMFCCSID`, a new file takes the table’s CCSID, which is usually EBCDIC.
- The file has no byte order mark. IBM describes [how to add one](https://www.ibm.com/support/pages/how-add-byte-order-mark-bom-codes-stmf-created-cpytoimpf-utf-8) if the receiver needs it.

### Receiving on IBM i

SFTP does not look inside a file, so the tag it leaves comes from the server’s settings, not from the content. Check the tag, correct it with `CHGATR` if it is wrong, and only then import with `CPYFRMIMPF`.

FTP has its own trap. When an ASCII upload creates a new database file, the server may [pick CCSID 500 as the best fit](https://www.ibm.com/support/pages/ftp-and-file-conversions-using-coded-character-set-identifiers-ccsid), and every `!` then shows as `|` on a system using 37. Create the file beforehand, or set `CRTCCSID` to `*USER` or `*SYSVAL` with `CHGFTPA`.

### Line endings

Database records have no line endings. They are added on export, and that is what `RCDDLM` controls. EBCDIC text files can end a line with either `15` or `25`, [depending on how the program was compiled](https://www.ibm.com/docs/zh/ssw_ibm_i_71/rtref/sc41560756.htm). If a converted file arrives as one long line, look there first.

### On the Cerberus side

Assume Cerberus stores the bytes it receives. This guide’s research found nothing in its documentation about EBCDIC conversion, so test before relying on it for FTP clients that send `TYPE E`.

Scripts that Cerberus runs can change the encoding too. In Windows PowerShell 5.1, [per Microsoft](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding):

| Command | What it does by default |
| --- | --- |
| `Out-File` and `>` | Write UTF-16 with a byte order mark |
| `Export-Csv` | Writes ASCII, so accented letters are lost |
| `Get-Content` | Reads a file with no byte order mark as the Windows code page, so UTF-8 accents garble |

Pass `-Encoding` every time. To move a file without changing it, use `Copy-Item` or `Move-Item`, not `Get-Content` and `Set-Content`.

## Diagnosing a garbled file

Look at the bytes before changing anything, because opening and saving a file can convert it again. In PowerShell, `Format-Hex` shows them. On IBM i, `DSPF STMF('/in/a.csv')` with F10 does.

| What you see | Likely cause | Fix |
| --- | --- | --- |
| `Ã©` where `é` should be | UTF-8 read as Windows-1252 | Read it as UTF-8 |
| `�` in place of accents | Windows-1252 or Latin-1 read as UTF-8 | Read it as Windows-1252, or convert it |
| `ï»¿` before the first column name | UTF-8 byte order mark not recognised | Remove the mark, or read as UTF-8 with BOM |
| `ÉÕåÖÉÃÅ` and runs of `@` | EBCDIC sent unconverted | Export again with `STMFCCSID(1208)` |
| `C9D5E5` instead of words | Column or job tagged 65535 | Tag it with the real CCSID |
| Words right, but `!`, `[` or `^` wrong | Two EBCDIC code pages confused, such as 37 and 500 | Correct the CCSID |
| Text right, numbers unreadable | Packed decimal put through a text conversion | Export with `CPYTOIMPF` |
| A zero byte between letters | UTF-16 read as a one-byte encoding | Read as UTF-16, or write UTF-8 |
| `?` where a character was | The target encoding had no such character | Convert again from the original, to UTF-8 |

Most of these are reversible, because the bytes are intact and only the reading was wrong. Three are not: a `?` or a `�` that has been saved into the file, and packed numbers that went through a text conversion. Keep the original until the result has been checked.

### Rules that prevent most of it

- Use UTF-8 for every new interface, and write that in the file specification.
- State the byte order mark and the line ending there as well.
- Convert once, at the edge of the IBM i, and name the encoding in the command.
- Test with real awkward data: `é`, `€`, `!`, `[` and a negative number. Plain letters hide most faults.

## Sources

The IBM pages are mostly for IBM i 7.3 and 7.4, so check the page for your own release before relying on a default. The byte values were checked by converting them with Python’s built-in code page tables.

**RFCs and web standards**

- [RFC 20](https://www.rfc-editor.org/rfc/rfc0020), [RFC 183](https://www.rfc-editor.org/rfc/rfc183.html), [RFC 2277](https://www.rfc-editor.org/rfc/rfc2277), [RFC 2781 (UTF-16)](https://www.rfc-editor.org/rfc/rfc2781), [RFC 3629 (UTF-8)](https://www.rfc-editor.org/rfc/rfc3629), [RFC 5198](https://datatracker.ietf.org/doc/html/rfc5198.html), [RFC 8259 (JSON)](https://www.rfc-editor.org/rfc/rfc8259), and the RFC Editor’s [list of character set RFCs](https://www.rfc-editor.org/subjects/character-sets/)
- [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/) and [W3Techs usage figures](https://w3techs.com/technologies/overview/character_encoding)

**IBM i**

- [CCSID values](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/nls/rbagsccsidcdepgscharsets.htm), [the QCCSID system value](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/ddp/rbal1apendixqccsid.htm) and [CCSID recommendations](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_73/nls/rbagsccsidgenrecom.htm)
- [Converting stream files](https://www.ibm.com/support/pages/node/6207186), [CPYTOIMPF](https://ibm.com/docs/it/ssw_ibm_i_74/cl/cpytoimpf.htm) and [a tag that disagrees with the content](https://www.ibm.com/support/pages/node/645229)
- [FTP and CCSIDs](https://www.ibm.com/support/pages/ftp-and-file-conversions-using-coded-character-set-identifiers-ccsid), [FTP numeric fields](https://www.ibm.com/support/pages/ftp-ascii-file-members-between-pc-and-os400) and [FTPS compared with SFTP](https://www.ibm.com/support/pages/ftp-ssl-versus-sftp)
- [CCSID 65535 in ACS Data Transfer](https://www.ibm.com/support/pages/node/6217631)

**Other**

- [PowerShell character encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding)
- [EBCDIC on Wikipedia](https://en.wikipedia.org/wiki/EBCDIC), for its history
