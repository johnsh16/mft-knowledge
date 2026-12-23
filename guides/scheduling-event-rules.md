# Scheduling and event rules: what starts a transfer

23 December 2026. About 15 minutes to read.

> **TL;DR**
>
> A transfer starts for one of two reasons: a clock said so, or something happened. Schedules and event rules are how you write those reasons down. Most trouble comes from the cases nobody wrote down: a run that was missed, a run that took too long, or a file that never came.
>
> - **MFT:** This is the “managed” part. The protocols move one file once. Schedules and rules make it happen every night, react to what arrives, and tell someone when it goes wrong.
> - **IBM i:** It has its own scheduler. [`ADDJOBSCDE`](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_73/cl/addjobscde.htm) submits a job at a set time, but does not promise that the job will begin then. It also lets you choose what happens if the system was down.
> - **Db2:** A [trigger](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_71/cl/addpftrg.htm) is an event rule inside the database: it calls a program when a row changes. Use it to note that there is work to do, not to send the file.
> - **DataPower:** Its pollers look for files at a set interval, and it can [run a rule every so many seconds](http://integr8consulting.blogspot.com/2013/06/basic-scheduling-on-ibm-datapower_22.html). It has no calendar, so “weekdays at six” belongs in another scheduler.

![Started by a clock: a scheduled task in Cerberus, a job schedule entry on IBM i, a scheduled rule or poller on DataPower. Started by an event: an event rule in Cerberus, a program waiting on a data queue on IBM i, a trigger in Db2, a request from a client on DataPower. Db2 has no clock of its own here and uses the IBM i job scheduler.](images/scheduling-systems.png)

*The same two ideas in four systems*

## Two ways to start work

| | A schedule | An event |
| --- | --- | --- |
| Starts when | The time comes | Something happens |
| Typical use | Nightly export, folder scan, clean-up | Upload finished, login failed, file deleted |
| Delay | Up to one interval | Usually very short |
| Cost when idle | One run every interval | Almost none |
| Notices that something did **not** happen | Yes | No |
| After an outage | Can catch up, if told to | What happened meanwhile may be lost |

![A file arrives between two scans. The event rule starts at once. The scheduled scan starts at its next run, up to one interval later.](images/scheduling-clock-event.png)

*One file, noticed two ways*

The row about things that did not happen is the most useful one. No event fires for a file that never arrived. Only a clock can notice that, which is why a sound design nearly always has both.

### Which events a transfer server can see

A transfer server raises events for work that it does itself. If a partner uploads by SFTP, the server knows the moment the upload ends. If an application on the same machine saves a file straight into the folder, the server took no part and raises nothing.

So ask how each file gets there:

- **Through the server:** use an event rule on the transfer.
- **Around the server,** from an application, a file share or a script: use a scheduled scan.

A rule that “never fires” is often the second case with the first solution.

## Schedules

A schedule answers three questions: when to run, what to do, and what to do when that is not possible. The third is usually left at its default, and few people know what the default is.

### Choosing an interval

A scan every minute feels safe, but someone pays for it. Scanning 200 folders every minute is 288,000 folder listings a day, most of which find nothing.

On average, a file waits half an interval. If the partner collects once a day, a scan every 15 minutes is just as good as one every minute. Choose the longest interval that the business can accept, and spread start times so that everything does not begin on the hour.

### When a run is missed

The server restarts at 02:00 and the job was due at 02:05. What happens next depends on the product:

| Scheduler | After a missed run |
| --- | --- |
| Windows Task Scheduler | Nothing, [by default](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-settingstype-complextype). With `StartWhenAvailable` on, it runs later, [after a delay of 10 minutes](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-startwhenavailable) unless changed |
| IBM i job schedule entry | Your choice, with the `RCYACN` setting: submit it, submit it on hold, or skip it. Several missed runs of a repeating job become one |
| MOVEit Automation | Runs due [before it was started](https://docs.progress.com/bundle/moveit-automation-web-admin-help-2025/page/How-Schedules-Work.html) are not made up |
| Cerberus | The [help page](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingScheduledTasks.htm) does not say. Test it on a server that does not matter |

Neither answer is always right. A missed folder scan needs no catching up, because the next one finds the same files. A missed nightly export probably does, unless it is now 10:00 and the data has moved on.

The best protection is a job that does not care. “Send everything not yet sent” gives the right result whenever it runs. “Send yesterday’s file” gives the wrong one if it runs a day late.

### When a run takes too long

A job runs every 5 minutes. One night the file is large and the run takes 12. Two more runs come due while it is still working.

![A 12-minute run with a 5-minute schedule, under three policies. Skip: the runs due at 5 and 10 are dropped and the next starts at 15. Queue: they wait and start one after another once the first ends at 12. Overlap: they start on time beside the first and may handle the same file.](images/scheduling-overlap.png)

*Three policies for the same late run*

- **Skip** is the safest for scans. Windows Task Scheduler [does this by default](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-settingstype-complextype), under the name `IgnoreNew`.
- **Queue** loses nothing, but if runs are always longer than the interval the queue never empties.
- **Overlap** is the dangerous one. Two copies see the same file, and both send it.

Products mix these. MOVEit Automation will not start a second copy of a running task, but [makes up one missed run](https://docs.progress.com/bundle/moveit-automation-web-admin-help-2025/page/How-Schedules-Work.html), never more.

A fourth approach avoids the question. A DataPower poller [counts its interval from the end of the last cycle](https://public.dhe.ibm.com/software/iea/content/com.ibm.iea.wdatapower/wdatapower/1.0/xi50/381DataPowerFileTransfer.pdf), not from its start, so cycles cannot pile up. The price is that start times drift.

### When the clocks change

In most of the United States, one night in March has no 02:30 and one night in November has two 01:30s. Schedulers treat these nights differently:

| Scheduler | Spring: the hour that is skipped | Autumn: the hour that repeats |
| --- | --- | --- |
| [IBM i](https://www.ibm.com/support/pages/node/643569) | Jobs due in the gap all start at once, in no set order | Jobs do not run twice |
| [Debian cron](https://manpages.debian.org/unstable/cron/cron.8.en.html) | Jobs with a fixed time run soon after the change | They are not run again |
| Windows, Cerberus | Not clearly documented for current versions | Not clearly documented for current versions |

The IBM i case catches people out. If an export is due at 02:10 and its transfer at 02:40, both start at 03:00, and the transfer may go first.

The simple remedy is to schedule nothing important between 01:00 and 03:00. If a partner is in another country, write down whose clock the agreed time uses. For some weeks of the year, the two places are not the usual number of hours apart.

### Calendars

“Every weekday” is not “every business day”. Holidays, month end and quarter end are business rules, and most simple schedulers know nothing about them.

On IBM i, `ADDJOBSCDE` can omit up to 20 dates and has a value for the last day of the month. Use it, because a monthly job set for the 31st [does not run](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_73/cl/addjobscde.htm) in a shorter month. Where a scheduler has no calendar, let the job run every day and check at the start whether there is anything to do.

## Event rules

An event rule reads as a sentence: **when** this happens, **if** these things are true, **do** this.

![An event, such as a file transfer, goes to the conditions: is it an upload, did it succeed, is it in the right folder, is the name final. If all match, the actions run in order: copy to the archive, then send to the partner. If sending fails, its failure action emails the support team.](images/scheduling-rule.png)

*Event, conditions, actions*

### When: the event

The event decides which facts the rule can use. A transfer event knows the user, the path and whether the upload worked. A “user blocked” event knows an address and has no file. Cerberus offers [16 kinds](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingEventRules.htm), and passes the facts to the actions as variables in double braces, such as `{{LFP}}` for the full path of the file.

### If: the conditions

Most faulty rules are too generous. Four conditions belong in nearly every rule that handles uploads:

| Condition | What goes wrong without it |
| --- | --- |
| It was an upload, not a download | A partner collecting the file triggers the rule again |
| It succeeded | The rule processes half a file |
| It is in the expected folder, or from the expected user | One client’s rule acts on another client’s files |
| The name is final | The rule picks up `invoices.csv.part` |

Two settings deserve a second look:

- **All or any.** With “any”, adding a condition makes the rule fire more often. With “all”, it fires less often. People who add a condition to tighten a rule expect “all”.
- **Commas.** In Cerberus, a comma in a condition’s value means “or”. A file name that contains a comma needs care. Version 13.2 [added a way](https://www.cerberusftp.com/releasenotes/) to treat a comma as a plain character.

### Do: the actions

Actions run in order, so the order is part of the design. Put the step that protects the data first: copy to the archive, then send, then delete. If the send fails, the archive copy still exists.

Then decide what each failure does. In Cerberus there are [two separate settings](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingEventRules.htm):

- **Stop on failure** skips the remaining actions. Without it, a rule that failed to send a file goes on to delete it.
- **A failure action** runs only if its own action fails. Use it to send an alert or to try once more.

### Rules that set each other off

An action can cause an event. A rule that copies each new file into a folder can be triggered by its own copy, if something watches that folder too. The result is a loop that fills a disk.

Never let a rule write to a folder that it, or a scan feeding it, also reads. Separate folders for arriving, working, done and failed prevent this, and they show at a glance where each file has got to.

## Using both: the scan and the rule

For files that arrive around the server, a schedule and a rule work as a pair. The schedule looks, and the rule acts.

![A scheduled task scans a folder every few minutes. It raises one event for each file found. A rule whose condition names that task sends the file. On success the file moves to a done folder. If it is left in place, the next scan finds it again.](images/scheduling-scan.png)

*A scan raises one event for each file*

A scan has no memory. It reports what is in the folder now, not what is new. That has two consequences.

**A file left in place is sent again.** The rule must move, rename or delete each file once it has been handled.

**A file can still be sent twice.** Suppose the send works and the server stops before the move. The next scan finds the file and sends it again. No setting closes that gap completely, so choose which side to fail on:

| Order | If it stops half way | Suits |
| --- | --- | --- |
| Send, then move | The file may be sent twice | Most business files, if the receiver can spot a repeat |
| Move, then send | The file may not be sent at all | Files where a repeat does harm, with an alert on the working folder |

Spotting a repeat is the receiver’s job, and it is easier if each file carries something unique, such as a batch number or a date and sequence in the name. A partner who loads the same payment file twice has a much worse day than one who receives it late.

If several machines look at the same folder, each must **claim** a file before working on it. Renaming is the usual way, because only one of them can succeed. DataPower pollers [do this for you](https://www.ibm.com/docs/en/SS9H2Y_10.6.x/commands/sftppollerhandlercommands.html). The habit is described in [the Windows guide](windows-calls.md#finding-new-files) and [the SFTP guide](sftp.md#when-a-connection-drops) from the point of view of whoever writes the file.

## Chains: do not guess when the last step will end

Many nightly processes are a row of start times: export at 03:00, send at 03:30, load at 04:00. Each gap is a guess about how long the step before will take. It works until the data grows.

![With fixed times, an export that ends at 03:40 is overtaken by the send at 03:30, which sends yesterday’s file or half of today’s. With a chain, the send starts when the export has finished, at 03:40, and the load follows it.](images/scheduling-chain.png)

*The same late export, with and without a chain*

Let each step start the next one instead:

- **In one job.** The program that exports also sends, once the export has succeeded.
- **By the file itself.** The export writes a temporary name and renames it when finished. The arrival of the final name starts the next step.
- **By a marker file.** When several files belong together, send an empty `batch.done` last, and let only that name trigger the work.

Where a fixed time cannot be avoided, make the job check that its input is there and is today’s, and stop loudly if not.

## When nothing happens

The worst failure in MFT is silence. The partner did not send, so no event fired, so no rule ran, so no alert went out. Everybody finds out on Thursday.

![Three checks. A rule failed: its failure action raises an alert. The file never came: a scheduled check at the agreed time finds the folder empty and raises an alert. The scheduler itself stopped: only a check from another system notices.](images/scheduling-silence.png)

*Each kind of silence needs its own check*

- **Expected files.** For each regular file, write down the time it is due and check just after. This is a scheduled job, because no event can do it.
- **Success, too.** An alert that fires only on failure looks the same whether all is well or the alerting is broken. A short daily summary proves that both work.
- **The scheduler itself.** A stopped scheduler cannot report that it has stopped. Something outside it has to look.

## Retries

A schedule is already a retry: if a scan fails now, the next one tries again. A rule fires once. If its action fails and nothing else is set up, that file waits for a person.

Three rules keep retries useful:

1. **Retry what can pass.** A busy file or a dropped connection may work in a minute. A refused login will not, and repeated attempts can lock the account. The [overview](mft-overview.md#the-same-ideas-in-different-words) shows how each protocol tells you which is which.
2. **Wait longer each time.** One minute, then five, then fifteen. A partner’s server that has just restarted does not need every client at once.
3. **Stop, and say so.** After the last attempt, move the file to a failed folder and raise an alert.

## On IBM i, Db2 and DataPower

### IBM i: submitted is not started

A job schedule entry puts a job on a **job queue** at the set time. The job begins when the queue lets it. It waits if the queue is held, if no active subsystem serves it, or if the subsystem is already running as many jobs as it may. A transfer that is “late” on IBM i is often sitting in a queue.

This entry runs an export on weekdays at 03:30, and submits it after a restart if the system was down at the time:

```
ADDJOBSCDE JOB(INVEXPORT) CMD(CALL PGM(MYLIB/INVEXPORT))
           FRQ(*WEEKLY) SCDDATE(*NONE)
           SCDDAY(*MON *TUE *WED *THU *FRI)
           SCDTIME(033000) RCYACN(*SBMRLS)
```

`WRKJOBSCDE` lists the entries. The same list is available [in SQL](https://www.ibm.com/support/pages/qsys2scheduledjobinfo), which is handy for finding everything due in one night:

```
SELECT * FROM QSYS2.SCHEDULED_JOB_INFO
```

For events, IBM i programs often wait on a **data queue**. A program can [wait for ever](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/rzajq/rzajqudfreceivedtaq.htm) without polling, and wakes when a message arrives.

### Db2: let the trigger leave a note

A trigger calls a program before or after a row is added, changed or deleted. It is tempting to send a file from there. Avoid it, for two reasons. The application that changed the row waits while the trigger runs, so a slow partner makes a slow order screen. And the change may still be rolled back after the file has gone.

![The application adds an order. The trigger writes a message to a data queue and returns at once. A separate job, waiting on the queue, exports the data and sends the file.](images/scheduling-trigger.png)

*The trigger leaves a note, and another job does the slow work*

Let the trigger put a short message on a data queue, or a row in a “to send” table, and let a separate job do the transfer. The table has one advantage: if it is written as part of the same transaction, a rollback removes the note as well. A data queue message normally stays.

### DataPower: intervals, not calendars

Most DataPower work starts with an event, the arrival of a request. Two things start by the clock:

- **Pollers** look in a folder on an FTP or SFTP server, wait, and look again. IBM’s own training material advises [polling often in small batches](https://public.dhe.ibm.com/software/iea/content/com.ibm.iea.wdatapower/wdatapower/1.0/xi50/381DataPowerFileTransfer.pdf), so that one cycle does not bring a flood.
- **Scheduled rules**, set in the XML manager, run a processing rule every so many seconds. There is no client, so there is [nobody to reply to](https://community.ibm.com/community/user/discussion/scheduled-processing-policy-rule) and no incoming address or headers for the rule to use. A rule that works when called by a client can fail here for that reason. Have it log its own result.

For a real timetable, let IBM i, Windows or an MFT server send DataPower a request at the right moment.

## What this means on a Cerberus server

Cerberus has both halves in its Event Manager: **Scheduled Tasks** and **Event Rules**.

- **Tasks repeat by** minute, hour, day, week, weekday, month or year. A task with no start date [runs immediately](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingScheduledTasks.htm), so set one before saving anything that sends or deletes.
- **Scanning takes two parts.** A task with the [Scan A Folder](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/FolderScanningEvent.htm) action raises a File Scanned event for each file. A rule then acts on it, with a condition that `{{TASK}}` equals the task’s name. They are joined only by that name, so renaming the task can break the pair without an error.
- **Always include the task condition.** A File Scanned rule without it answers every scan on the server.
- **Remote folders can be scanned too**, but Cerberus [cannot delete files on a remote server](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/FolderScanningEvent.htm). The same files are found on every run unless a script removes them, or the rule filters by age.
- **WinSCP’s `.filepart` names.** WinSCP can upload under a temporary name. Cerberus suggests [a condition that skips it](https://support.cerberusftp.com/hc/en-us/articles/208598076-Troubleshooting-WinSCP-Uploads-Dealing-with-filepart-Extension-in-File-Transfer-Event-Rules), or a rule on the rename.
- **Scripts run as the service account,** not as you. Exit code 0 means [only that the script ran](https://support.cerberusftp.com/hc/en-us/articles/7789515237907-Troubleshooting-scripts-or-applications-executed-by-Cerberus-Events-and-Scheduled-Task-Actions), so have the script return another number when its work fails.
- **Times in events** were in GMT before version 2025.4, and [are now local](https://www.cerberusftp.com/releasenotes/). Check any rule or report that compares them after an upgrade.

### Reading a failure

| What you see | Likely cause | First check |
| --- | --- | --- |
| The rule never fires | The file did not come through the server | How the file arrives. Use a scan |
| The scan runs, the rule does not | The task name and the rule’s condition differ | `{{TASK}}`, and whether both are switched on |
| It fires twice for one upload | Downloads or temporary names are not excluded | The four conditions above |
| The same file goes out every few minutes | It is never moved after sending | The last action, and its permissions |
| “File in use”, or half a file | The rule ran before the upload was finished | [Temporary names](windows-calls.md#finding-new-files) |
| A script ends with code 259 | It ran past its time limit, or is waiting for an answer | A prompt such as an unknown host key |
| It works by hand, not on schedule | A different account or folder | The service account’s permissions |
| Runs start later and later | Runs take longer than the interval | How long one run takes |
| An IBM i job did not start on time | It was submitted and is waiting | The job queue and its subsystem |
| It failed on one night in March | The clocks changed | Anything due between 02:00 and 03:00 |

### Questions to answer for every job

Copy this list into the notes of each new schedule or rule:

1. What starts it, and does that event reach this server?
2. What if a run is missed? What if one is still running?
3. What marks a file as done, and what if it is handled twice?
4. What happens after the last retry, and who is told?
5. When is the file due, and what checks that it came?

## Sources

The IBM i commands were not run on a real system, and nothing here was tested on a Cerberus server or a DataPower appliance. The advice on overlap, claiming files, chains, retries and missing files is general practice, not taken from one source. So is the statement that a trigger holds up the program that caused it.

**Cerberus**

- [Creating and editing scheduled tasks](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingScheduledTasks.htm), [creating and editing event rules](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/CreatingEditingEventRules.htm), [rule examples](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/RuleExamples.htm) and [folder scanning](https://documentation.cerberusftp.com/cerberusftpuserguide/Content/EventManagement/FolderScanningEvent.htm)
- [WinSCP and .filepart](https://support.cerberusftp.com/hc/en-us/articles/208598076-Troubleshooting-WinSCP-Uploads-Dealing-with-filepart-Extension-in-File-Transfer-Event-Rules), [scripts run by events](https://support.cerberusftp.com/hc/en-us/articles/7789515237907-Troubleshooting-scripts-or-applications-executed-by-Cerberus-Events-and-Scheduled-Task-Actions) and [release notes](https://www.cerberusftp.com/releasenotes/)

**IBM i and Db2**

- [ADDJOBSCDE](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_73/cl/addjobscde.htm), [time zones and clock changes](https://www.ibm.com/support/pages/node/643569) and [SCHEDULED_JOB_INFO](https://www.ibm.com/support/pages/qsys2scheduledjobinfo)
- [ADDPFTRG](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_71/cl/addpftrg.htm) and [RECEIVE_DATA_QUEUE](https://www.ibm.com/support/knowledgecenter/ssw_ibm_i_74/rzajq/rzajqudfreceivedtaq.htm)

**DataPower**

- [SFTP poller commands](https://www.ibm.com/docs/en/SS9H2Y_10.6.x/commands/sftppollerhandlercommands.html) and [IBM training slides on file transfer](https://public.dhe.ibm.com/software/iea/content/com.ibm.iea.wdatapower/wdatapower/1.0/xi50/381DataPowerFileTransfer.pdf) (2010, version 3.8.1, so check the details on yours)
- [Basic scheduling on DataPower](http://integr8consulting.blogspot.com/2013/06/basic-scheduling-on-ibm-datapower_22.html) (a consultant’s article from 2013) and [a user discussion of scheduled rules](https://community.ibm.com/community/user/discussion/scheduled-processing-policy-rule)

**Other schedulers**

- Windows Task Scheduler: [default settings](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-settingstype-complextype), [missed starts](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-startwhenavailable) and [overlap policies](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset?view=windowsserver2025-ps)
- [How schedules work in MOVEit Automation](https://docs.progress.com/bundle/moveit-automation-web-admin-help-2025/page/How-Schedules-Work.html) and [Debian cron](https://manpages.debian.org/unstable/cron/cron.8.en.html)
