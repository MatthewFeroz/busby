// Busby enclosure for:
//   - Waveshare 13.3-inch e-Paper HAT (K), 960x680
//   - Raspberry Pi 5
//   - Waveshare e-Paper Driver HAT Rev2.3
//
// Paste this entire file into https://cases.frameos.net/
// The model depends on FrameOS's case1.scad.

include <case1.scad>;

/* [View settings] */
view_mode = "print_horizontal"; // [print_vertical, print_horizontal, stacked, exploded, only_case, only_thick_border, only_panel_cover]

/* [Case depth] */
panel_cover_depth = 1.6;
panel_depth = 1.35; // 0.15 mm deeper than the nominal 1.20 mm panel
case_depth = 28.0;  // Room for a Pi 5, cooler, wiring, and driver board
back_depth = 2.0;
fillet_radius = 2.5;

/* [Panel dimensions] */
// Waveshare 13.3-inch K panel: 286.32 x 212.26 x 1.20 mm
panel_width = 286.32;
panel_height = 212.26;
clearance = 0.4;

// Conservative opening, covering about 0.5 mm of the active area on each edge.
// Verify these four values against the physical panel before the final print.
panel_bezel_left = 5.9;
panel_bezel_right = 5.9;
panel_bezel_top = 4.7;
panel_bezel_bottom = 13.4;

/* [Border and inner padding] */
panel_border_left = 12.0;
panel_border_right = 12.0;
panel_border_top = 12.0;
panel_border_bottom = 12.0;

case_inner_padding_left = 4.0;
case_inner_padding_right = 4.0;
case_inner_padding_top = 4.0;
case_inner_padding_bottom = 4.0;

/* [Thick border] */
// Disabled to keep the frame slim. Enable it later if you want the chunky trim.
thick_border = false;
thick_border_width = 12.0;
thick_border_extra_depth = 15.0;

/* [Panel ribbon cable] */
// The K panel's 12.5 mm ribbon exits from the bottom center.
panel_cable_gap_left = 0;
panel_cable_gap_right = 0;
panel_cable_gap_top = 0;
panel_cable_gap_bottom = 18.0;
panel_cable_gap_size = 3.0;
case_cable_gap_depth = 4.0;

/* [Screws] */
screw_offset_left = 4.6;
screw_offset_right = 4.6;
screw_offset_top = 4.6;
screw_offset_bottom = 4.6;

extra_screws_top = [0.333, 0.667, 0, 0, 0];
extra_screws_bottom = [0.36, 0.64, 0, 0, 0];
extra_screws_left = [0.333, 0.667, 0, 0, 0];
extra_screws_right = [0.17, 0.83, 0, 0, 0];

/* [Center support] */
case_center_support_vertical = false;
case_center_support_horizontal = false;

/* [Case side holes] */
// Approximate 16 mm power-cable slot at the Pi 5 USB-C end.
// Test this location before the final print and adjust the offset if needed.
case_hole_left_top = 0;
case_hole_left_bottom = 0;
case_hole_right_top = 0;
case_hole_right_bottom = 0;
case_hole_top_left = 0;
case_hole_top_right = 0;
case_hole_bottom_left = 16.0;
case_hole_bottom_right = 0;

case_hole_bottom_left_offset = 104.0;
case_hole_top_depth = 1.2;
case_hole_bottom_depth = 1.2;

/* [Kickstand] */
kickstand = false;
kickstand_width = 115;
kickstand_height_percentage = 74;
kickstand_leg_bridge_offset_percentage = 14;
kickstand_hinge_top_extra_leverage = 5;
kickstand_leg_bridge_height = 6.5;
kickstand_depth = 6.7;

/* [USB breakout cutout] */
// This FrameOS option is for a separate USB breakout, not the Pi 5 port.
usb_cutout = false;

/* [Hanging holes] */
// Two landscape-oriented keyholes along the top edge.
hanging_holes = [
    ["top", 25],
    ["top", 75]
];

/* [SD card adapter cutout] */
sd_card_in_leg = false;
sd_card_in_usb_cutout = false;

/* [Rear cooling] */
// Cooling slots are generated inside the Pi mounting pattern below.
rear_cooling = false;

/* [Raspberry Pi 5 mounting holes] */
pi_pinholes = true;
pi_pinholes_cooling = true;
pi_pinholes_cooling_gap = 5.7;
pi_pinholes_orientation = "horizontal";
pi_pinholes_x_percentage = 50;
// Shifted upward to leave a dedicated driver-board bay below it.
pi_pinholes_y_percentage = 65;
pi_pinholes_diameter = 2.8; // M2.5 screw clearance
pi_pinholes_spacer = 5.0;
pi_pinholes_spacer_height = 3.0;

// Pi 5 mounting-hole pattern. FrameOS defaults to Pi Zero's 58 x 23 mm.
pi_pinholes_width = 58;
pi_pinholes_height = 49;

/* [Waveshare e-Paper Driver HAT mount] */
// Rev2.3 drawing:
//   Board: 65.0 x 32.2 mm
//   Holes: 3.0 mm diameter on a 58.0 x 25.0 mm pattern
//
// Install the board rotated 180 degrees:
//   - 24-pin FPC connector faces the bottom-center panel ribbon opening
//   - 9-pin connector faces the Raspberry Pi
// Connect the driver board to the Pi with Waveshare's included 9-pin cable.
driver_hat_mount = true;
driver_hat_board_width = 65.0;
driver_hat_board_height = 32.2;
driver_hat_hole_width = 58.0;
driver_hat_hole_height = 25.0;
driver_hat_pin_diameter = 2.7;
driver_hat_spacer_diameter = 6.0;
driver_hat_spacer_height = 3.0;
driver_hat_bottom_edge_clearance = 0.8;

/* [Side buttons] */
side_buttons_left = [];
side_buttons_right = [];
side_buttons_top = [];
side_buttons_bottom = [];

/* [Debug] */
cross_section_percentage = 0;
vertical_print_scale = 1.004;
kickstand_rotation = 0;

/*
 * Extra geometry not provided by FrameOS case1.scad.
 *
 * The four pins are centered horizontally and positioned just inside the
 * bottom wall. They use the same back-mounted pin-and-spacer construction as
 * case1.scad's Raspberry Pi mount.
 */
module driver_hat_mount_pins() {
    driver_hat_hole_x =
        (frame_full_width - driver_hat_hole_width) / 2;

    // Rev2.3 is installed upside-down, so the lower hole center is 3.5 mm
    // from the board edge. Keep that edge clear of the inner bottom wall.
    driver_hat_hole_y =
        frame_full_height
        - panel_border_bottom
        - case_inner_padding_bottom
        - driver_hat_bottom_edge_clearance
        - 3.5
        - driver_hat_hole_height;

    driver_hat_hole_locations = [
        [driver_hat_hole_x,                         driver_hat_hole_y],
        [driver_hat_hole_x + driver_hat_hole_width, driver_hat_hole_y],
        [driver_hat_hole_x,                         driver_hat_hole_y + driver_hat_hole_height],
        [driver_hat_hole_x + driver_hat_hole_width, driver_hat_hole_y + driver_hat_hole_height]
    ];

    for (loc = driver_hat_hole_locations) {
        // Alignment pin through the board's 3.0 mm mounting hole.
        translate([loc[0], loc[1], -0.11])
        cylinder(
            d = driver_hat_pin_diameter,
            h = case_depth + 0.22
        );

        // Shoulder supporting the PCB above the rear wall.
        translate([
            loc[0],
            loc[1],
            case_depth - driver_hat_spacer_height - 0.11
        ])
        cylinder(
            d = driver_hat_spacer_diameter,
            h = driver_hat_spacer_height + 0.22
        );
    }
}

/*
 * Match the transformations that case1.scad applies to the case body for
 * every supported export orientation.
 */
module render_driver_hat_mount_pins() {
    rotate(
        view_mode == "print_vertical"
        ? [90, 180, 180]
        : [0, 180, 0]
    )
    translate(
        view_mode == "print_vertical"
        ? [-frame_full_width / 2, -frame_full_height * vertical_print_scale, 0]
        : [-frame_full_width / 2, -frame_full_height / 2, 0]
    )
    scale([
        1,
        view_mode == "print_vertical" ? vertical_print_scale : 1,
        1
    ])
    driver_hat_mount_pins();
}

if (
    driver_hat_mount
    && view_mode != "only_panel_cover"
    && view_mode != "only_thick_border"
) {
    render_driver_hat_mount_pins();
}
