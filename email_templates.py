# ============================================================
# IVACCESS — Email Templates
# Brand: Luxury Dark / Art Deco  |  Gold: #C9A84C  |  Dark: #141414
# All styles are inline — required for email client compatibility
# ============================================================

# ── Shared primitives ────────────────────────────────────────
GOLD        = "#C9A84C"
GOLD_LIGHT  = "#E8C96A"
GOLD_DARK   = "#8A6A1E"
DARK_BG     = "#0D0D0D"
DARK_CARD   = "#1A1A1A"
DARK_BORDER = "#2A2A2A"
WHITE       = "#F0EDE6"
MUTED       = "#706C62"
SUCCESS     = "#2ECC71"
DANGER      = "#E74C3C"
INFO        = "#3498DB"


def _base(inner_html: str, preview_text: str = "") -> str:
    """
    Wraps any inner block in the full branded email shell.
    `preview_text` appears in the inbox snippet line.
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
  <title>IVACCESS</title>
  <!--[if mso]>
  <noscript><xml><o:OfficeDocumentSettings>
    <o:PixelsPerInch>96</o:PixelsPerInch>
  </o:OfficeDocumentSettings></xml></noscript>
  <![endif]-->
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@400;600;700&family=Outfit:wght@300;400;500;600&display=swap');
    body {{ margin:0; padding:0; background:{DARK_BG}; font-family:'Outfit',Arial,sans-serif; }}
    a {{ color:{GOLD}; text-decoration:none; }}
    @media only screen and (max-width:600px) {{
      .outer {{ padding: 12px !important; }}
      .card  {{ padding: 24px 16px !important; border-radius: 12px !important; }}
      .cta-btn {{ display:block !important; text-align:center !important; }}
      .detail-table td {{ display:block !important; width:100% !important; }}
    }}
  </style>
</head>
<body style="margin:0;padding:0;background-color:{DARK_BG};">

  <!-- Preview text (hidden) -->
  <div style="display:none;max-height:0;overflow:hidden;mso-hide:all;color:{DARK_BG};font-size:1px;line-height:1px;">
    {preview_text}&nbsp;‌&nbsp;‌&nbsp;‌&nbsp;‌&nbsp;‌&nbsp;‌
  </div>

  <table width="100%" cellpadding="0" cellspacing="0" border="0"
         style="background-color:{DARK_BG};min-height:100vh;">
    <tr>
      <td align="center" class="outer" style="padding:32px 16px;">

        <!-- Card -->
        <table width="100%" cellpadding="0" cellspacing="0" border="0"
               style="max-width:580px;">

          <!-- Gold top bar -->
          <tr>
            <td style="background:linear-gradient(90deg,{GOLD_DARK},{GOLD},{GOLD_LIGHT},{GOLD},{GOLD_DARK});
                        height:3px;border-radius:12px 12px 0 0;font-size:0;line-height:0;">&nbsp;</td>
          </tr>

          <!-- Main card body -->
          <tr>
            <td class="card"
                style="background-color:{DARK_CARD};
                       border:0.5px solid #2A2A2A;
                       border-top:none;
                       border-radius:0 0 16px 16px;
                       padding:32px 36px;">

              {inner_html}

            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding:24px 0 8px;text-align:center;">
              <p style="margin:0;font-family:'Outfit',Arial,sans-serif;font-size:11px;
                         color:{MUTED};letter-spacing:1px;text-transform:uppercase;">
                Powered by
                <span style="color:{GOLD};font-weight:600;letter-spacing:2px;">IVACCESS</span>
              </p>
              <p style="margin:6px 0 0;font-family:'Outfit',Arial,sans-serif;font-size:10px;color:#3A3730;">
                You received this because you were invited via the IVACCESS platform.
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


# ── Reusable inner blocks ────────────────────────────────────

def _logo_block() -> str:
    return f"""
    <div style="text-align:center;margin-bottom:28px;padding-bottom:24px;
                border-bottom:0.5px solid #2A2A2A;">
      <span style="font-family:'Cormorant Garamond',Georgia,serif;font-size:28px;
                    font-weight:700;color:{GOLD};letter-spacing:4px;
                    text-transform:uppercase;">IVACCESS</span>
    </div>"""


def _divider() -> str:
    return f"""
    <div style="height:0.5px;background:linear-gradient(90deg,transparent,{GOLD_DARK},transparent);
                margin:24px 0;opacity:0.4;"></div>"""


def _cta_button(label: str, url: str) -> str:
    return f"""
    <table width="100%" cellpadding="0" cellspacing="0" border="0"
           style="margin:28px 0 8px;">
      <tr>
        <td align="center">
          <!--[if mso]>
          <v:roundrect xmlns:v="urn:schemas-microsoft-com:vml"
            href="{url}"
            style="height:48px;v-text-anchor:middle;width:220px;"
            arcsize="20%" stroke="f"
            fillcolor="{GOLD}">
            <w:anchorlock/>
            <center style="color:#0D0D0D;font-family:sans-serif;font-size:14px;font-weight:700;">
              {label}
            </center>
          </v:roundrect>
          <![endif]-->
          <!--[if !mso]><!-->
          <a href="{url}" class="cta-btn"
             style="background-color:{GOLD};color:#0D0D0D;
                    font-family:'Outfit',Arial,sans-serif;font-size:14px;
                    font-weight:700;letter-spacing:0.5px;
                    padding:14px 32px;border-radius:8px;
                    display:inline-block;text-decoration:none;
                    box-shadow:0 4px 20px rgba(201,168,76,0.35);">
            {label}
          </a>
          <!--<![endif]-->
        </td>
      </tr>
    </table>"""


def _detail_row(icon: str, label: str, value: str) -> str:
    """Single row in the event details block."""
    return f"""
      <tr>
        <td style="padding:8px 0;vertical-align:top;width:28px;
                    font-size:16px;">{icon}</td>
        <td style="padding:8px 0 8px 4px;vertical-align:top;
                    font-family:'Outfit',Arial,sans-serif;font-size:11px;
                    color:{MUTED};text-transform:uppercase;letter-spacing:1px;
                    white-space:nowrap;width:64px;">{label}</td>
        <td style="padding:8px 0 8px 12px;vertical-align:top;
                    font-family:'Outfit',Arial,sans-serif;font-size:13px;
                    color:{WHITE};font-weight:500;">{value}</td>
      </tr>"""


def _details_block(date: str, time: str, venue: str, seats: str | int = None) -> str:
    rows = _detail_row("📅", "Date", date or "TBA")
    rows += _detail_row("🕐", "Time", time or "TBA")
    rows += _detail_row("📍", "Venue", venue or "TBA")
    if seats is not None:
        rows += _detail_row("🎟", "Seats", str(seats))
    return f"""
    <table cellpadding="0" cellspacing="0" border="0" class="detail-table"
           style="background-color:#202020;border-radius:10px;
                  border:0.5px solid #2A2A2A;padding:8px 16px;
                  margin:20px 0;width:100%;">
      {rows}
    </table>"""


def _banner_block(banner_url: str) -> str:
    return f"""
    <div style="margin:-32px -36px 28px;border-radius:0;">
      <img src="{banner_url}" alt="Event Banner"
           width="580" style="width:100%;max-height:220px;object-fit:cover;
                               display:block;border-radius:0;" />
    </div>"""


# ════════════════════════════════════════════════════════════
# 1. GUEST INVITE — WhatsApp fallback / Email channel
# ════════════════════════════════════════════════════════════

def guest_invite_html(
    guest_name: str,
    event_name: str,
    event_date: str,
    event_time: str,
    event_venue: str,
    rsvp_url: str,
    seats: int = 1,
    banner_url: str = None,
) -> str:
    """
    Branded invite email sent to guests.
    Usage:
        html = guest_invite_html(...)
        send_email(subject=f"You're Invited to {event_name} 🎪",
                   recipient=email, html_body=html, text_body=...)
    """
    banner = _banner_block(banner_url) if banner_url else ""

    inner = f"""
    {banner}
    {_logo_block()}

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:11px;
               color:{GOLD};letter-spacing:3px;text-transform:uppercase;
               margin:0 0 8px;">You're Invited</p>

    <h1 style="font-family:'Cormorant Garamond',Georgia,serif;font-size:32px;
                font-weight:700;color:{WHITE};margin:0 0 8px;line-height:1.15;">
      {event_name}
    </h1>

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;margin:0 0 4px;font-weight:300;line-height:1.6;">
      Hello <strong style="color:{WHITE};font-weight:600;">{guest_name}</strong>,
    </p>
    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;margin:0;font-weight:300;line-height:1.6;">
      You have been formally invited. Your seat is reserved — please RSVP
      to confirm your attendance.
    </p>

    {_divider()}
    {_details_block(event_date, event_time, event_venue, seats)}
    {_cta_button("Accept &amp; View My QR Code", rsvp_url)}

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:11px;
               color:{MUTED};text-align:center;margin:16px 0 0;line-height:1.6;">
      Can't click the button?<br>
      <a href="{rsvp_url}" style="color:{GOLD};word-break:break-all;">{rsvp_url}</a>
    </p>"""

    return _base(inner, preview_text=f"Your invitation to {event_name} is ready")


# ════════════════════════════════════════════════════════════
# 2. CO-HOST WELCOME (new account created)
# ════════════════════════════════════════════════════════════

def cohost_new_account_html(
    full_name: str,
    event_name: str,
    email: str,
    temp_password: str,
    login_url: str,
) -> str:
    """New user created when adding a co-host."""
    inner = f"""
    {_logo_block()}

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:11px;
               color:{GOLD};letter-spacing:3px;text-transform:uppercase;
               margin:0 0 8px;">Co-Host Access</p>

    <h1 style="font-family:'Cormorant Garamond',Georgia,serif;font-size:28px;
                font-weight:700;color:{WHITE};margin:0 0 16px;line-height:1.2;">
      You've been added as a Co-Host
    </h1>

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;font-weight:300;line-height:1.7;margin:0 0 4px;">
      Hello <strong style="color:{WHITE};font-weight:600;">{full_name}</strong>,
    </p>
    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;font-weight:300;line-height:1.7;margin:0;">
      You have been granted co-host access for
      <strong style="color:{WHITE};">{event_name}</strong>.
      Your IVACCESS account has been created — use the credentials below to log in.
    </p>

    {_divider()}

    <!-- Credentials block -->
    <table cellpadding="0" cellspacing="0" border="0"
           style="background-color:#202020;border-radius:10px;
                  border:0.5px solid #2A2A2A;padding:20px 24px;
                  margin:20px 0;width:100%;">
      <tr>
        <td style="padding:6px 0;">
          <p style="margin:0;font-family:'Outfit',Arial,sans-serif;font-size:10px;
                     color:{MUTED};letter-spacing:1.5px;text-transform:uppercase;">
            Email
          </p>
          <p style="margin:4px 0 0;font-family:'Courier New',monospace;font-size:14px;
                     color:{WHITE};font-weight:600;">{email}</p>
        </td>
      </tr>
      <tr>
        <td style="padding:12px 0 6px;border-top:0.5px solid #2A2A2A;">
          <p style="margin:0;font-family:'Outfit',Arial,sans-serif;font-size:10px;
                     color:{MUTED};letter-spacing:1.5px;text-transform:uppercase;">
            Temporary Password
          </p>
          <p style="margin:4px 0 0;font-family:'Courier New',monospace;font-size:15px;
                     color:{GOLD};font-weight:700;letter-spacing:2px;">{temp_password}</p>
        </td>
      </tr>
    </table>

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:12px;
               color:{MUTED};line-height:1.6;margin:0 0 4px;">
      ⚠️ Please change your password immediately after logging in.
    </p>

    {_cta_button("Log In to IVACCESS", login_url)}"""

    return _base(inner, preview_text=f"Your co-host access for {event_name}")


# ════════════════════════════════════════════════════════════
# 3. CO-HOST NOTIFICATION (existing account)
# ════════════════════════════════════════════════════════════

def cohost_existing_account_html(
    full_name: str,
    event_name: str,
    login_url: str,
) -> str:
    """Existing user added as co-host to a new event."""
    inner = f"""
    {_logo_block()}

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:11px;
               color:{GOLD};letter-spacing:3px;text-transform:uppercase;
               margin:0 0 8px;">Co-Host Access</p>

    <h1 style="font-family:'Cormorant Garamond',Georgia,serif;font-size:28px;
                font-weight:700;color:{WHITE};margin:0 0 16px;line-height:1.2;">
      New Event Assignment
    </h1>

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;font-weight:300;line-height:1.7;margin:0 0 4px;">
      Hello <strong style="color:{WHITE};font-weight:600;">{full_name}</strong>,
    </p>
    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;font-weight:300;line-height:1.7;margin:0;">
      You have been added as a co-host for
      <strong style="color:{WHITE};">{event_name}</strong>.
      Log in to your IVACCESS dashboard to manage the event.
    </p>

    {_divider()}
    {_cta_button("Open My Dashboard", login_url)}"""

    return _base(inner, preview_text=f"You're now a co-host for {event_name}")


# ════════════════════════════════════════════════════════════
# 4. RSVP CONFIRMATION (sent to guest after they RSVP)
# ════════════════════════════════════════════════════════════

def rsvp_confirmation_html(
    guest_name: str,
    event_name: str,
    event_date: str,
    event_time: str,
    event_venue: str,
    qr_url: str,          # link to the QR / invite view page
    seats: int = 1,
) -> str:
    """Confirmation email sent when a guest accepts the RSVP."""
    inner = f"""
    {_logo_block()}

    <!-- Gold tick badge -->
    <div style="text-align:center;margin-bottom:20px;">
      <span style="display:inline-block;background:rgba(46,204,113,0.1);
                    border:0.5px solid rgba(46,204,113,0.3);
                    color:{SUCCESS};border-radius:99px;
                    padding:6px 18px;font-family:'Outfit',Arial,sans-serif;
                    font-size:11px;font-weight:600;letter-spacing:1.5px;
                    text-transform:uppercase;">
        ✓ &nbsp;Attendance Confirmed
      </span>
    </div>

    <h1 style="font-family:'Cormorant Garamond',Georgia,serif;font-size:30px;
                font-weight:700;color:{WHITE};margin:0 0 8px;text-align:center;
                line-height:1.2;">
      See you there, {guest_name}!
    </h1>
    <p style="font-family:'Outfit',Arial,sans-serif;font-size:14px;
               color:#C8C4BA;font-weight:300;line-height:1.7;
               margin:0 0 4px;text-align:center;">
      Your RSVP for <strong style="color:{WHITE};">{event_name}</strong>
      has been confirmed.
    </p>

    {_divider()}
    {_details_block(event_date, event_time, event_venue, seats)}
    {_cta_button("View My QR Code &amp; Ticket", qr_url)}

    <p style="font-family:'Outfit',Arial,sans-serif;font-size:12px;
               color:{MUTED};text-align:center;margin:16px 0 0;line-height:1.6;">
      Present your QR code at the entrance for seamless check-in.
    </p>"""

    return _base(inner, preview_text=f"You're confirmed for {event_name}!")


# ════════════════════════════════════════════════════════════
# 5. PLAIN-TEXT FALLBACKS  (always send alongside HTML)
# ════════════════════════════════════════════════════════════

def guest_invite_text(
    guest_name: str,
    event_name: str,
    event_date: str,
    event_time: str,
    event_venue: str,
    rsvp_url: str,
    seats: int = 1,
) -> str:
    return (
        f"Hello {guest_name},\n\n"
        f"You are invited to: {event_name}\n\n"
        f"Date:  {event_date or 'TBA'}\n"
        f"Time:  {event_time or 'TBA'}\n"
        f"Venue: {event_venue or 'TBA'}\n"
        f"Seats: {seats}\n\n"
        f"RSVP & view your QR code:\n{rsvp_url}\n\n"
        f"— IVACCESS"
    )


def cohost_new_account_text(
    full_name: str, event_name: str,
    email: str, temp_password: str, login_url: str,
) -> str:
    return (
        f"Hello {full_name},\n\n"
        f"You have been added as a co-host for: {event_name}\n\n"
        f"Login Email:       {email}\n"
        f"Temp Password:     {temp_password}\n"
        f"Login URL:         {login_url}\n\n"
        f"Please change your password after logging in.\n\n"
        f"— IVACCESS"
    )


def cohost_existing_account_text(
    full_name: str, event_name: str, login_url: str,
) -> str:
    return (
        f"Hello {full_name},\n\n"
        f"You have been added as a co-host for: {event_name}\n\n"
        f"Log in here: {login_url}\n\n"
        f"— IVACCESS"
    )


def rsvp_confirmation_text(
    guest_name: str, event_name: str,
    event_date: str, event_time: str,
    event_venue: str, qr_url: str, seats: int = 1,
) -> str:
    return (
        f"Hello {guest_name},\n\n"
        f"Your attendance at {event_name} is confirmed!\n\n"
        f"Date:  {event_date or 'TBA'}\n"
        f"Time:  {event_time or 'TBA'}\n"
        f"Venue: {event_venue or 'TBA'}\n"
        f"Seats: {seats}\n\n"
        f"View your QR code / ticket:\n{qr_url}\n\n"
        f"— IVACCESS"
    )