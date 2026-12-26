# Visitors App user guide

Follow a visit from setup through reporting. This guide covers system
administrators, site managers and visitors. [Download the PDF version](USER-GUIDE.pdf).
The screenshots were captured with Playwright against an isolated local app;
the site, staff and visitor shown are fictional. Your screen and data may differ.

## Contents

- [Roles at a glance](#roles-at-a-glance)
- [Sign in as staff](#sign-in-as-staff)
- [System administrator: set up a site](#system-administrator-set-up-a-site)
  - [Create a site](#create-a-site)
  - [Add and assign managers](#add-and-assign-managers)
  - [Set the weekly schedule](#set-the-weekly-schedule)
- [Site manager: prepare for visitors](#site-manager-prepare-for-visitors)
  - [Open an assigned site](#open-an-assigned-site)
  - [Register visitors](#register-visitors)
  - [Activate check-in](#activate-check-in)
- [Visitor: check in at the kiosk](#visitor-check-in-at-the-kiosk)
- [Staff: review and export reports](#staff-review-and-export-reports)
- [Close or reopen check-in](#close-or-reopen-check-in)
- [Help and privacy](#help-and-privacy)

## Roles at a glance

| Action | System administrator | Site manager | Visitor |
|---|---|---|---|
| Create sites, staff, assignments and schedules | Yes | No; schedule is view-only | No |
| Register visitors and run check-in | Any active site | Assigned active sites | Check in at kiosk |
| View reports | All sites, including archived sites | Assigned sites | No |

## Sign in as staff

1. Open the application URL provided by your administrator.
2. Enter your active staff email and select **Send sign-in code**.
3. Retrieve the email, enter its six-digit code and select **Verify & sign in**.
   The code expires after 10 minutes and permits up to five verification attempts.
4. If needed, use **Resend code** after the wait period. Contact your
   administrator if your account is inactive or the email does not arrive.

![Staff email and one-time code sign-in](user-guide-sign-in.png)

## System administrator: set up a site

### Create a site

1. On the workspace, choose **Create sites**.
2. Enter the site name, street address, city, state and ZIP code.
3. Enter a valid IANA time zone, such as `America/Los_Angeles`, and select
   **Save site**. The time zone controls the local session day and schedule.

![Create a site dialog](user-guide-create-site.png)

### Add and assign managers

1. Select **Manage staff**, then **Add staff**.
2. Enter the manager's name and email, choose **Manager**, and select **Save
   staff**. Add other administrators only when appropriate.
3. On the site card, select **Assign managers**. Check one or more active
   managers and select **Save assignments**. Repeat for other sites as needed.
4. Use **Edit** in the team list to change details or deactivate staff.
   Deactivated staff cannot sign in.

![Add a staff member dialog](user-guide-add-manager.png)

![Assign managers to a site](user-guide-assign-manager.png)

### Set the weekly schedule

1. Select **Open site** on the site card, then select **Schedules**.
2. Enable each open day, set its local opening and closing times, and select
   **Save schedule**. Closing must be later than opening on the same day.
3. An empty schedule permits check-in at any time. Once any day is configured,
   check-in is allowed only on configured days during their hours. Managers may
   view but not edit the schedule.

![Weekly schedule with enabled days](user-guide-schedule.png)

## Site manager: prepare for visitors

### Open an assigned site

1. Sign in with your staff email. Under **Pick your site**, find your assigned
   active site and select **Open site**.
2. If the site is missing, ask an administrator to check your active account,
   site status and assignment. Use **Schedules** to view opening times.

![Manager workspace showing an assigned site](user-guide-manager-workspace.png)

### Register visitors

1. On the **Visitors** tab, choose **Add visitor**.
2. Enter a name and, optionally, an email address; select **Save visitor**.
   Use **Edit** or **Remove** to maintain the directory. Removing a visitor
   preserves past visits.
3. For a list, select **Excel template**, fill in `Name` and optional `Email`,
   then select **Upload Excel** and choose the `.xlsx` file. Correct any
   validation errors and upload again; the entire workbook is validated before
   import. The limits are 5 MB compressed, 30 MB uncompressed and 10,000 rows;
   formulas are not accepted.

![Add visitor dialog](user-guide-add-visitor.png)

### Activate check-in

1. During the site's scheduled hours, select **Activate session**. An inactive
   site cannot be activated. The counter shows checked-in and registered visitors.
2. Select **Open kiosk** on the visitor-facing device. **This signs the staff
   member out** before showing the kiosk. Keep the kiosk link private: anyone
   holding the active link can access visitor check-in.

![Manager site page with an activated session](user-guide-session.png)

## Visitor: check in at the kiosk

1. On the site's open kiosk, type at least two characters of your registered name.
2. Select your name in the results. A confirmation appears briefly and the screen
   returns to the search box for the next visitor.
3. If your name is missing, the wrong person has the same name, or check-in is
   closed, ask a staff member for help. Already checked-in visitors cannot
   check in twice in the same daily session. No visitor login is required.

![Visitor kiosk searching for a fictional visitor](user-guide-kiosk.png)

## Staff: review and export reports

1. Sign back in as staff if using the kiosk device, then select **Reports** or
   **Site reports** from a site.
2. Choose a start date, end date and optional site; select **Apply filters**.
   The date range is UTC; visit timestamps in the table display in the device's
   time zone.
3. Review total visits, unique visitors, daily trends, site rollups and visit
   history. Managers see only assigned sites; administrators can report across
   sites, including archived ones.
4. Select **Export CSV** when records are present. The history and CSV include
   at most 1,000 returned visit records; summary counts can cover more. Handle
   the export according to your organization's privacy and retention policy.

![Manager report showing a fictional visit](user-guide-reports.png)

## Close or reopen check-in

- On a site workspace showing an open session, select **Close session** and
  confirm. Its kiosk stops accepting check-ins.
- After opening the kiosk or navigating away, staff must sign in and open the
  site again. The page does not restore the open-session controls automatically.
  During permitted hours, **Activate session** restores the controls but rotates
  the kiosk link: the old kiosk stops working. Select **Close session** if closing,
  or **Open kiosk** to use the replacement link. Outside scheduled hours the
  kiosk cannot accept check-ins, and activation is unavailable.
- A new activation on the same local day reuses that day's session and existing
  attendance; it does not permit a second check-in for the same visitor.

## Help and privacy

- If no sign-in email arrives, wait for the resend period, check your mailbox
  and ask an administrator to verify your account and email delivery service.
- If activation fails, check the site's time zone, configured schedule and
  active status. An unconfigured schedule permits all hours.
- If the kiosk link is unavailable or has been replaced, ask staff to open the
  current kiosk. Do not send kiosk links or visitor exports to unauthorized people.
- Administrators can use the clearly marked California demo dataset for training;
  its attendance is fictional. Clearing it permanently removes tagged demo
  sites and their associated demo visitors, sessions and visits.
