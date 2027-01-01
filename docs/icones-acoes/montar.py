"""Gera ponte_sc/web/acoes-icones.js: o ícone de cada botão da aba Ações.

Uso: npm pack @tabler/icons, extrair e rodar  python docs/icones-acoes/montar.py <pasta do pacote>
Ação nova: ponha uma linha em ICONES. Ação sem ícone aparece no app com o nome escrito.
O teste no fim impede dois botões do catálogo com o mesmo desenho e o mesmo selo.
"""
import json
import math
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
WEB = RAIZ / "ponte_sc" / "web"

# ação -> ícone do Tabler (ou de PROPRIOS). Sufixos (_on, _off, _up...) herdam o ícone da base e ganham um selo.
ICONES = """
v_flightready rocket
v_toggle_landing_system trem
v_deploy_landing_system trem-baixar
v_retract_landing_system trem-recolher
v_vtol helicopter
v_master_mode_cycle arrows-exchange
v_master_mode_set_nav navigation
v_master_mode_set_scm swords
v_master_mode_set_stealth ghost-2
v_ifcs_vector_decoupling unlink
v_ifcs_toggle_gforce_safety heart-rate-monitor
v_ifcs_gsafe heart-rate-monitor
v_ifcs_proximity_assist helicopter-landing
v_ifcs_toggle_esp focus-auto
v_ifcs_esp focus-auto
v_ifcs_speed_limiter gauge
v_ifcs_throttle_swap_mode player-track-next
v_ifcs_gravity_compensation planet
v_ifcs_wind_compensation wind
v_ifcs_stability scale
v_ifcs_command windsock
v_ifcs_reset_gmeter_max restore
v_flight_advanced_hud dashboard
v_toggle_qdrive_engagement galaxy
v_atc_request building-broadcast-tower
v_toggle_docking_request plug-connected
v_transform_cycle transform
v_transform_deploy arrows-maximize
v_transform_retract arrows-minimize
v_autoland map-pin-down
v_atc_loading_area_request truck-loading
v_toggle_jump_request whirl
v_dock_toggle_view device-cctv
v_space_brake hand-stop
v_ifcs_throttle_set_sticky pinned
v_ifcs_throttle_set_normal pinned-off
v_accel_range chart-arrows-vertical
v_auto_precision_mode ruler-measure
v_ifcs_core cpu
v_toggle_yaw_roll_swap rotate-3d
v_toggle_relative_mouse_mode mouse
v_strafe_trim_reset keyframe-align-center
v_cycle_pitch_ladder_mode line-height
v_power power
v_power_set power
v_power_toggle_shields shield
v_power_set_shields shield
v_power_toggle_thrusters turbina
v_power_set_thrusters turbina
v_power_toggle_weapons crosshair
v_power_set_weapons crosshair
v_power_throttle battery-charging
v_engineering_assignment_engine engine
v_engineering_assignment_shields shield-bolt
v_engineering_assignment_weapons bolt
v_engineering_assignment_reset equal
v_cooler_throttle snowflake
v_set_flight_mode plane
v_toggle_flight_mode plane
v_set_guns_mode focus-2
v_toggle_guns_mode focus-2
v_set_scan_mode scan
v_toggle_scan_mode scan
v_set_quantum_mode atom-2
v_toggle_quantum_mode atom-2
v_set_mining_mode pick
v_toggle_mining_mode pick
v_set_salvage_mode recycle
v_toggle_salvage_mode recycle
v_set_refuel_mode gas-station
v_toggle_refuel_mode gas-station
v_set_missile_mode bomb
v_toggle_missile_mode bomb
v_invoke_ping radar-2
v_operator_mode_cycle_back circle-arrow-left
v_operator_mode_cycle_forward circle-arrow-right
v_target_hail phone-call
v_cycle_industrial_mode tools
v_scanning_trigger_scan scan-eye
v_inc_scan_focus_level zoom-in
v_dec_scan_focus_level zoom-out
v_weapon_gimbals_state_toggle lock-square-rounded
v_weapon_gimbals_state_set_locked lock-check
v_weapon_gimbals_state_set_unlocked lock-off
v_weapon_gimbals_unlocked_cycle_source eye-cog
v_weapon_aim_type_cycle current-location
v_weapon_staggered_fire arrows-shuffle
v_weapon_pip_prec_line line-dashed
v_weapon_pip_toggle_lead_lag target-arrow
v_weapon_pip_set_lag chevrons-left
v_weapon_pip_set_lead chevrons-right
v_weapon_pip_combination_type_toggle target
v_weapon_pip_combination_type_set_single circle-dot
v_weapon_pip_combination_type_set_combined_weapon_group circles
v_weapon_pip_fade eye-dotted
v_weapon_ui_scale zoom-scan
v_weapon_convergence_distance_set_default arrow-merge
v_lights bulb
v_light_amplification moon-stars
v_open_all_doors porta-aberta
v_close_all_doors door
v_toggle_all_doors door-enter
v_lock_all_doors lock
v_unlock_all_doors lock-open
v_toggle_all_doorlocks key
v_enter_remote_turret_1 device-gamepad 1
v_enter_remote_turret_2 device-gamepad 2
v_enter_remote_turret_3 device-gamepad 3
v_starmap map-2
v_eject parachute
v_emergency_exit door-exit
v_self_destruct skull
v_toggle_running_lights sun-high
v_toggle_cabin_lights lamp
v_toggle_all_portlocks lock-cog
v_lock_all_ports link
v_unlock_all_ports link-off
v_mfd_quick_action_repair_all tool
v_view_cycle_fwd camera-rotate
v_view_look_behind arrow-back-up
v_look_ahead_enable eye-up
v_horn speakerphone
v_toggle_cursor_input pointer
v_jettison_volatile_cargo package-export
stopwatch_trigger stopwatch
stopwatch_reset clock-x
v_comm_open_chat message-plus
v_comm_show_chat messages
v_hud_open_scoreboard trophy
pc_pit_ship_systems menu-2 NAVE
pc_pit_flight_systems menu-2 VOO
pc_pit_vehicle_actions menu-2 AÇÕES
pc_pit_weapons_systems menu-2 ARMAS
pc_pit_remote_turrets menu-2 TORRE
pc_pit_miningmode_actions menu-2 MINA
v_mfd_select_view_self_status device-desktop-heart
v_mfd_select_view_target_status device-desktop-pin
v_mfd_select_view_scanning device-desktop-search
v_mfd_select_view_configuration device-desktop-cog
v_mfd_select_view_comms device-desktop-share
v_mfd_select_view_ifcs device-desktop-up
v_mfd_select_view_diagnostics device-desktop-analytics
v_mfd_select_view_resource_network device-desktop-bolt
v_mfd_interact_cycle_forwards player-skip-forward
v_mfd_interact_cycle_backwards player-skip-back
v_mfd_movement_up arrow-up
v_mfd_movement_down arrow-down
v_mfd_movement_left arrow-left
v_mfd_movement_right arrow-right
v_mfd_soft_select_mfd_primary device-desktop-star
v_mfd_soft_select_cast_left layout-align-left
v_mfd_soft_select_cast_right layout-align-right
mobiglas device-watch
toggle_flashlight brightness-up
visor_wipe wiper-wash
pc_pit_inventory backpack
toggleEquipHelmet helmet
toggleAttachHelmet helmet-off
toggleHelmetState refresh
visor_next_mode square-arrow-right
visor_prev_mode square-arrow-left
toggle_ar_mode augmented-reality
thirdperson user-scan
objectives list-check
notification_accept check
ui_notification_accept checks
notification_decline x
ui_notification_decline circle-x
ui_notification_ignore bell-off
toggle_contact address-book
toggle_chat message
focus_on_chat_textinput keyboard
cycle_chat_lobby message-circle-2
downedRevivalRequest ambulance
dismiss_corpse_marker map-pin-off
force_respawn heartbeat
incapacitatedRespawn heart-broken
holster archive
inspect zoom
customize adjustments
drop hand-off
walk walk
crouch arrows-down
prone bed
pl_hud_open_scoreboard medal
pc_pit_player_actions menu-2 EU
pc_pit_emotes menu-2 GESTO
pc_pit_item_actions menu-2 ITEM
pc_pit_weapon_selection menu-2 ARMA
pc_pit_mobiglas_actions menu-2 MOBI
pc_pit_empty_backpack backpack-off
pc_personal_thought user-circle
foip_pushtotalk microphone
foip_pushtotalk_proximity users
foip_cyclechannel access-point
foip_viewownplayer camera-selfie
foip_recalibrate video
headtrack_enabled face-id
headtrack_hold hand-grab
headtrack_recenter_device focus-centered
headtrack_camera_enabled camera
hmd_toggle cardboards
hmd_recenter viewfinder
hmd_theater_mode_toggle movie
hmd_theater_screen_move arrows-move
hmd_lens_display_toggle eyeglass-2
emote_salute military-rank
emote_wave hand-move
emote_greet heart-handshake
emote_point hand-finger-right
emote_come hand-click
emote_wait hourglass
emote_agree thumb-up
emote_disagree thumb-down
emote_attention man
emote_atease mood-smile
emote_cheer confetti
emote_clap hand-three-fingers
emote_laugh mood-xd
emote_dance music
emote_bow chevrons-down
emote_sit armchair
emote_sleep zzz
emote_taunt mood-tongue
emote_threaten sword
emote_rude hand-middle-finger
emote_flex barbell
emote_whistle mood-sing
emote_angry mood-angry
emote_bored mood-empty
emote_cry mood-cry
emote_gasp mood-surprised
emote_gloat crown
emote_failure mood-sad
emote_chicken feather
emote_burp mood-sick
emote_blah message-dots
emote_flirt mood-heart
emote_smell flower
emote_launch rocket
emote_cs_forward arrow-big-up
emote_cs_left arrow-big-left
emote_cs_right arrow-big-right
emote_cs_stop hand-stop
emote_cs_yes circle-check
emote_cs_no ban
"""
SELOS = [("_on", "ON"), ("_off", "OFF"), ("_toggle", ""), ("_increase", "+"), ("_increment", "+1"), ("_up", "+"),
         ("_decrease", "−"), ("_decrement", "−1"), ("_down", "−"), ("_max", "MÁX"), ("_min", "MÍN")]

# desenhos nossos (o Tabler não tem trem de pouso): barriga da nave, perna com escora e duas rodas
def trem(x):
    return (f'<path d="M{x-7} 3h14M{x} 3v14M{x+5} 3l-5 6M{x-3} 17h6"/>'
            f'<rect x="{x-6.5}" y="13" width="3.5" height="8" rx="1.5"/><rect x="{x+3}" y="13" width="3.5" height="8" rx="1.5"/>')


def turbina(pas=7):
    """Turbina vista de frente: carcaça, cubo e pás curvas."""
    p = lambda r, a: f"{12 + r * math.cos(math.radians(a)):.1f} {12 + r * math.sin(math.radians(a)):.1f}"
    d = "".join(f"M{p(2.5, a)}Q{p(6, a + 4)} {p(8.9, a + 34)}" for a in (360 * i / pas for i in range(pas)))
    return f'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5"/><path d="{d}"/>'


PROPRIOS = {"turbina": turbina(),
            "porta-aberta": '<path d="M3 21h3M13 21h8M6 21v-16a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v16M6.6 3.6l6.4 3.4v15.5l-7 -1.5M10 13.5v.01"/>',
            "trem": trem(12),
            "trem-baixar": trem(8) + '<path d="M20 7v10M17.5 14.5l2.5 2.5l2.5 -2.5"/>',
            "trem-recolher": trem(8) + '<path d="M20 17v-10M17.5 9.5l2.5 -2.5l2.5 2.5"/>'}

# usados na barra do topo da aba
BARRA = ["wand", "rocket", "walk", "apps"]


def base():
    d = {}
    for ln in ICONES.strip().splitlines():
        p = ln.split()
        d[p[0]] = (p[1], p[2] if len(p) > 2 else "")
    return d


def resolver(a, mapa):
    """(ícone, selo, segurar) da ação, ou None."""
    if a in mapa:
        return (*mapa[a], 0)
    m = re.match(r"(.+?)_(short|long|hold)$", a)
    if m:
        r = resolver(m[1], mapa)
        return r and (r[0], r[1], int(m[2] != "short"))
    m = re.match(r"v_mfd_soft_select_mfd_(\d+)$", a)
    if m:
        return ("device-desktop", m[1], 0)
    for suf, selo in SELOS:
        if a.endswith(suf) and a[:-len(suf)] in mapa:
            i, s = mapa[a[:-len(suf)]]
            # v_power_toggle_x / v_toggle_x_mode: liga e desliga, sem selo
            return (i, selo or s, 0)
    return None


def main():
    pacote = Path(sys.argv[1])
    cat = json.loads((WEB / "acoes_ptbr.json").read_text(encoding="utf-8"))
    mapa, de, falta, vistos = base(), {}, [], {}
    for g in cat["grupos"]:
        for a in [*g["acoes"], *g.get("novas", {})]:
            r = resolver(a, mapa)
            if not r:
                falta.append(a)
                continue
            i, s, h = r
            if a.startswith("v_toggle_") and a.endswith("_mode") and "v_set_" + a[9:] in mapa:
                s = "↔"
            r = (i, s, h)
            if (g["nome"], r) in vistos:
                sys.exit(f"mesmo desenho: {a} e {vistos[g['nome'], r]} -> {r}")
            vistos[g["nome"], r] = a
            de[a] = [i, s, h] if h else [i, s] if s else [i]
    if falta:
        sys.exit("sem ícone: " + ", ".join(falta))
    svg = {}
    for i in sorted({v[0] for v in de.values()} | set(BARRA) | {e[0] for d in cat["estados"].values() for e in d.values()}):
        if i in PROPRIOS:
            svg[i] = PROPRIOS[i]
            continue
        t = (pacote / "icons" / "outline" / f"{i}.svg").read_text(encoding="utf-8")
        t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
        svg[i] = re.sub(r"\s*\n\s*", "", re.search(r"<svg[^>]*>(.*)</svg>", t, re.S)[1]).replace(" />", "/>")
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    (WEB / "acoes-icones.js").write_text(
        "/* Gerado por docs/icones-acoes/montar.py; não edite à mão.\n"
        "   Desenhos: Tabler Icons 3.65.0, licença MIT, Copyright (c) 2020-2026 Paweł Kuna\n"
        "   (menos os de trem de pouso, o da porta aberta e o da turbina, feitos para o app).\n"
        + "".join("   " + ln + "\n" if ln else "\n" for ln in
                  (pacote / "LICENSE").read_text(encoding="utf-8").split("Kuna", 1)[1].strip().splitlines())
        + "   ação: [desenho, selo, 1 = segurar] */\n"
        f"const ICONE_SVG = {j(svg)};\nconst ICONE_ACAO = {j(de)};\n", encoding="utf-8")
    print(len(de), "ações,", len(svg), "desenhos")


main()
