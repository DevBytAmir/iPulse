*** Settings ***
Documentation     System-level acceptance tests for the HR measurement, local
...               HRV analysis and history flows, driven through MenuController
...               with hardware I/O stubbed (see AppLibrary.py).
Library           AppLibrary.py
Library           Collections
Test Setup        Start Application


*** Test Cases ***
Measure Heart Rate End To End
    [Documentation]    main_menu -> hr_instruction -> hr_measuring -> hr_stopped -> main_menu.
    State Should Be    main_menu

    # Menu cursor starts on item 0 (Measure HR); Select enters it directly.
    Press Select
    Tick
    State Should Be    hr_instruction

    Press Select
    Tick
    State Should Be    hr_measuring

    Simulate Ppg Seconds    5    70
    ${bpm}=    Current Bpm
    Should Be True    ${bpm} > 0    A 5 s / 70 BPM signal should have produced a live BPM reading

    Press Select
    Tick
    State Should Be    hr_stopped

    Press Select
    Tick
    State Should Be    main_menu

Run Local HRV Analysis Offline
    [Documentation]    main_menu -> hrv_instruction -> hrv_collecting -> hrv_results, fully offline.
    State Should Be    main_menu

    # Menu item 1 (HRV Analysis) is one Down press from the default cursor.
    Press Down
    Tick
    State Should Be    main_menu

    Press Select
    Tick
    State Should Be    hrv_instruction

    Press Select
    Tick
    State Should Be    hrv_collecting

    Run Hrv Collection    70
    State Should Be    hrv_results

    ${screen}=    Last Displayed Screen
    Should Be Equal    ${screen}    show_hrv_results

    Press Select
    Tick
    State Should Be    main_menu

HRV Analysis Completes When Network Is Unavailable
    [Documentation]    MenuController must reach hrv_results without blocking
    ...                or crashing when the network is offline.
    Press Down
    Tick
    Press Select
    Tick
    State Should Be    hrv_instruction

    Press Select
    Tick
    State Should Be    hrv_collecting

    Run Hrv Collection    70
    State Should Be    hrv_results

    ${calls}=    Network Calls
    List Should Contain Value    ${calls}    publish_hrv
    List Should Contain Value    ${calls}    db_add_record

A Steady Pulse Gives Near-Zero Variability
    [Documentation]    A metronome-steady 72 BPM signal has no beat-to-beat variation,
    ...                so RMSSD and SDNN must come out within a few milliseconds of zero.
    Press Down
    Tick
    Press Select
    Tick
    Press Select
    Tick
    Run Hrv Collection    72
    State Should Be    hrv_results

    ${result}=    Hrv Result
    Should Be True    abs(${result}[mean_hr] - 72) < 1
    Should Be True    ${result}[rmssd] < 5    RMSSD ${result}[rmssd] ms
    Should Be True    ${result}[sdnn] < 5    SDNN ${result}[sdnn] ms

Live Waveform Animates And BPM Is Published Once A Second
    [Documentation]    The HR screen redraws every 50 ms so the waveform moves, while
    ...                BPM goes out over MQTT at most once per second.
    Go Online
    Press Select
    Tick
    Press Select
    Tick
    State Should Be    hr_measuring

    Simulate Ppg Seconds    10    70
    ${redraws}=    Screen Count    show_hr_measuring
    Should Be True    150 <= ${redraws} <= 260    ${redraws} redraws in 10 s
    ${published}=    Network Call Count    publish_hr
    Should Be True    ${published} <= 11    ${published} BPM messages in 10 s

Collection Screen Redraws Only When Its Numbers Change
    [Documentation]    30 s at 4 ms per tick is 7,500 ticks; the progress screen should
    ...                redraw about once per second and once per beat, not on every tick.
    Press Down
    Tick
    Press Select
    Tick
    Press Select
    Tick
    State Should Be    hrv_collecting

    Run Hrv Collection    70
    ${redraws}=    Screen Count    show_hrv_collecting
    Should Be True    ${redraws} < 100    ${redraws} redraws in 30 s

Browse History After An HRV Analysis
    [Documentation]    main_menu -> hrv -> results -> history_list -> history_detail -> history_list -> main_menu.
    Press Down
    Tick
    Press Select
    Tick
    Press Select
    Tick
    Run Hrv Collection    70
    State Should Be    hrv_results

    Press Select
    Tick
    State Should Be    main_menu

    Press Down
    Tick
    Press Select
    Tick
    State Should Be    history_list

    Press Select
    Tick
    State Should Be    history_detail
    ${screen}=    Last Displayed Screen
    Should Be Equal    ${screen}    show_history_detail

    Press Select
    Tick
    State Should Be    history_list

    Press Up
    Tick
    State Should Be    main_menu
