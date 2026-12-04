---
title: AppSession
parent: ui-controllers
order: 0
permalink: /developer-guide/ui-controllers/app-session/
---
`AppSession` holds the active learner, optional MIDI input, and Anki exporter. At startup, `main()` creates the session with the Qt application as its parent and passes it to `MainWindow`. The line `app.aboutToQuit.connect(session.shutdown)` registers the session’s cleanup method. Later, just before Qt leaves its main event loop, it emits the `aboutToQuit` signal. Qt then calls `session.shutdown()`, which closes the Anki exporter and disconnects the MIDI input if one is present.

{% include source-listing.html path="alto/__main__.py" start="session = AppSession(" end="window = MainWindow(session)" %}

:::{seealso}
- [Application launch]({{ '/developer-guide/application-launch/' | relative_url }})
- [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})
:::

## Window attachment

When `main()` calls `MainWindow(session)`, the new `MainWindow` calls `AppSession.for_window()` from its constructor. This helper connects two signals from the session to methods on that `MainWindow` instance. When the session emits `profile_changed`, the main window runs `_profile_changed()`. When the session emits `restart_failed`, the main window runs `_restart_failed()`.

{% include source-listing.html path="alto/ui/main_window.py" start="self.session = AppSession.for_window(" end=")" %}

`MainWindow` stores the returned session as `self.session` and reuses it when rebuilding the workspace. If a caller constructs `MainWindow()` without supplying a session, the helper creates one with that `MainWindow` as its parent.

<div class="component-diagrams window-diagrams app-session-diagrams">
<dialog id="session-overlay" aria-labelledby="session-overlay-title">
  <div class="session-overlay-bar">
    <strong id="session-overlay-title"></strong>
    <label class="session-chart-menu">Diagram <select></select></label>
    <button type="button" data-action="close" autofocus>Close</button>
  </div>
</dialog>
<div class="session-charts">
{% include app-session/picker.html %}
{% include app-session/session.html %}
{% include app-session/startup.html %}
{% include app-session/switch.html %}
{% include app-session/preferences.html %}
{% include app-session/recovery.html %}
{% include app-session/process.html %}
</div>
</div>
<script defer src="{{ '/assets/js/app-session-diagrams.js' | relative_url }}"></script>

## Profile switching

When a learner chooses another profile, `MainWindow` passes the chosen `Profile` to `session.switch_profile()`. The session closes the exporter showing the previous profile’s reviews, calls `learner.set_profile(profile)`, remembers the new profile ID, and emits `profile_changed`. By the time the window receives that signal and refreshes the catalog, the learner already has the new profile.

:::{seealso}
- [Profile switch walkthrough]({{ '/developer-guide/ui-components/profile-dialog/#profile-switch-walkthrough' | relative_url }})
:::

## Shutdown

When Alto quits, `shutdown()` closes the exporter and disconnects the MIDI port if the session has a MIDI input. This is why startup connects cleanup to the application’s quit signal.
