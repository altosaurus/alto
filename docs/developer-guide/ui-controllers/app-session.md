---
title: AppSession
parent: ui-controllers
order: 0
permalink: /developer-guide/ui-controllers/app-session/
---
`AppSession` holds the active learner, optional MIDI input, and Anki exporter. Its normal lifetime spans the application. During startup, `main()` creates the session with the Qt application as its parent, connects `aboutToQuit` to its shutdown handler, and passes the session to `MainWindow`. [Application launch]({{ '/developer-guide/application-launch/' | relative_url }}) · [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})

## Window attachment

`AppSession.for_window()` connects the window’s profile-change and restart-failure handlers to the supplied session and returns it. If a caller constructs `MainWindow()` without a session, the helper creates one owned by that window. In either case, rebuilding the workspace reuses `self.session`.

## Session and helper diagrams

Choose the button with four outward arrows beside **Fit** to open the diagram over the page. Switch diagrams using the tabs or, on smaller screens, the **Diagram** menu. Click an arrow or use the **Relationship** menu to read its explanation.

Use the **Zoom** slider to scale the diagram from 50% to 300%. In the overlay, you can also hold Ctrl and scroll to zoom around the pointer. Drag to pan at any zoom level, including 100%. Choose **Fit** to recenter the diagram at 100%, or press Escape to close the overlay.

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

When a learner chooses another profile, `MainWindow` passes the chosen `Profile` to `session.switch_profile()`. The session closes the exporter showing the previous profile’s reviews, calls `learner.set_profile(profile)`, remembers the new profile ID, and emits `profile_changed`. By the time the window receives that signal and refreshes the catalog, the learner already has the new profile. [Profile switch walkthrough]({{ '/developer-guide/ui-components/profile-dialog/#profile-switch-walkthrough' | relative_url }})

## Shutdown

When Alto quits, `shutdown()` closes the exporter and disconnects the MIDI port if the session has a MIDI input. This is why startup connects cleanup to the application’s quit signal.
