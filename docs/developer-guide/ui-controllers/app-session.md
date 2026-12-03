---
title: AppSession
parent: ui-controllers
order: 2
permalink: /developer-guide/ui-controllers/app-session/
---
`AppSession` holds the active learner, optional MIDI input, and Anki exporter. Its normal lifetime spans the application. During startup, `main()` creates the session with the Qt application as its parent, connects `aboutToQuit` to its shutdown handler, and passes the session to `MainWindow`. [Application launch]({{ '/developer-guide/application-launch/' | relative_url }}) · [AppSession API]({{ '/api/alto.application/class-appsession/' | relative_url }})

## Window attachment

`AppSession.for_window()` connects the window’s profile-change and restart-failure handlers to the supplied session and returns it. If a caller constructs `MainWindow()` without a session, the helper creates one owned by that window. In either case, rebuilding the workspace reuses `self.session`.

## Profile switching

When a learner chooses another profile, `MainWindow` passes the chosen `Profile` to `session.switch_profile()`. The session closes the exporter showing the previous profile’s reviews, calls `learner.set_profile(profile)`, remembers the new profile ID, and emits `profile_changed`. By the time the window receives that signal and refreshes the catalog, the learner already has the new profile. [Profile switch walkthrough]({{ '/developer-guide/ui-components/profile-dialog/#profile-switch-walkthrough' | relative_url }})

## Shutdown

When Alto quits, `shutdown()` closes the exporter and disconnects the MIDI port if the session has a MIDI input. This is why startup connects cleanup to the application’s quit signal.
