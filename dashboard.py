import os
import json
import pandas as pd
import numpy as np
import dash
from dash import dcc, html, Input, Output, State, MATCH
import plotly.graph_objects as go
from config import (
    SIGNALS,
    COLUMNS,
    MAPPING,
    ILLNESS_COLS,
    CONFIG_FILE,
    WINDOW,
    DEFAULT_RISK_THRESHOLD,
)


def get_rider_configs(rider):
    if not os.path.exists(CONFIG_FILE):
        return []

    with open(CONFIG_FILE, "r") as f:
        try:
            configs = json.load(f)
        except json.JSONDecodeError:
            return []

    # Return all configurations that match the given rider
    return [c for c in configs if c.get("rider") == rider]


def save_config(new_config):
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            try:
                configs = json.load(f)
            except json.JSONDecodeError:
                configs = []
    else:
        configs = []

    configs.append(new_config)

    with open(CONFIG_FILE, "w") as f:
        json.dump(configs, f, indent=2)


def interactive_rider_dashboard_normalized(
    df, window=WINDOW, default_risk_threshold=DEFAULT_RISK_THRESHOLD
):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])

    # Fill NaNs for illness data so severity is 0 if nothing is reported
    df[ILLNESS_COLS] = df[ILLNESS_COLS].fillna(0)

    # Scale illness
    df[ILLNESS_COLS] = df[ILLNESS_COLS] / 5

    signals = SIGNALS
    riders = sorted(df["rider_name"].unique())

    app = dash.Dash(__name__)

    app.layout = html.Div(
        [
            dcc.Store(id="all-configs-store"),
            dcc.Store(id="rider-config-store"),
            html.Div(
                [
                    # LEFT PANEL
                    html.Div(
                        [
                            html.H3("Performance Risk Dashboard"),
                            html.Label("Select Rider"),
                            dcc.Dropdown(
                                id="rider-dropdown",
                                options=[{"label": r, "value": r} for r in riders],
                                value=None,
                                clearable=False,
                            ),
                            # CONFIG LABEL SELECTOR CONTAINER
                            html.Div(
                                [
                                    html.Br(),
                                    html.Label("Select Config Label"),
                                    dcc.Dropdown(
                                        id="config-label-dropdown",
                                        clearable=False,
                                    ),
                                ],
                                id="config-label-container",
                                style={"display": "none"}, # Hidden by default
                            ),
                            html.Br(),
                            # DATE RANGE SELECTOR CONTAINER
                            html.Div(
                                [
                                    html.Label("Select Date Range"),
                                    dcc.DatePickerRange(
                                        id="date-picker-range",
                                        display_format="YYYY-MM-DD",
                                        style={"width": "100%", "marginBottom": "5px"},
                                    ),
                                    html.Button(
                                        "Reset Dates",
                                        id="reset-dates-button",
                                        n_clicks=0,
                                    ),
                                ],
                                id="date-range-container",
                                style={
                                    "display": "none"
                                },  # Hidden until rider is selected
                            ),
                            html.Br(),
                            html.Label("Select Signals"),
                            dcc.Dropdown(
                                id="signal-dropdown",
                                options=[{"label": s, "value": s} for s in signals],
                                multi=True,
                                value=[],
                            ),
                            html.Br(),
                            html.Label("Risk Threshold"),
                            dcc.Slider(
                                id="risk-threshold-slider",
                                min=0.5,
                                max=5,
                                step=0.1,
                                value=default_risk_threshold,
                                marks={i: str(i) for i in range(1, 6)},
                            ),
                            html.Br(),
                            html.Div(id="weight-sliders-container"),
                        ],
                        style={"width": "33%", "padding": "20px"},
                    ),
                    # RIGHT PANEL
                    html.Div(
                        [
                            dcc.Graph(id="risk-graph", style={"height": "750px"}),
                            html.Div(
                                id="parameter-summary",
                                style={
                                    "marginTop": "20px",
                                    "textAlign": "right",
                                    "fontSize": "16px",
                                },
                            ),
                            # CONFIG LABEL & SAVE BUTTON CONTAINER
                            html.Div(
                                [
                                    html.Label(
                                        "Config Label: ",
                                        style={
                                            "marginRight": "10px",
                                            "fontWeight": "bold",
                                        },
                                    ),
                                    dcc.Input(
                                        id="config-label-input",
                                        type="text",
                                        placeholder="Type config label",
                                        style={"marginRight": "10px", "width": "200px"},
                                    ),
                                    html.Button(
                                        "Save Parameters",
                                        id="save-button",
                                        n_clicks=0,
                                        disabled=True,
                                    ),
                                ],
                                style={
                                    "marginTop": "20px",
                                    "display": "flex",
                                    "justifyContent": "flex-end",
                                    "alignItems": "center",
                                },
                            ),
                            html.Div(
                                id="save-confirmation",
                                style={"marginTop": "20px", "textAlign": "right"},
                            ),
                        ],
                        style={"width": "67%", "padding": "20px"},
                    ),
                ],
                style={"display": "flex", "flexDirection": "row", "width": "100%"},
            ),
        ]
    )

    # LOAD ALL CONFIGS FOR RIDER & MANAGE LABEL DROPDOWN
    @app.callback(
        Output("all-configs-store", "data"),
        Output("config-label-dropdown", "options"),
        Output("config-label-dropdown", "value"),
        Output("config-label-container", "style"),
        Input("rider-dropdown", "value")
    )
    def handle_rider_selection(rider):
        if not rider:
            return [], [], None, {"display": "none"}
        
        configs = get_rider_configs(rider)
        
        if len(configs) == 0:
            # No configs saved for this rider
            return configs, [], None, {"display": "none"}
        elif len(configs) == 1:
            # One config found: automatically select it and hide the dropdown menu
            options = [{"label": configs[0]["label"], "value": configs[0]["label"]}]
            return configs, options, configs[0]["label"], {"display": "none"}
        else:
            # Multiple configs found: populate options, wait for user selection
            options = [{"label": c["label"], "value": c["label"]} for c in configs]
            return configs, options, None, {"display": "block"}

    # SET ACTIVE CONFIG BASED ON LABEL SELECTION
    @app.callback(
        Output("rider-config-store", "data"),
        Input("config-label-dropdown", "value"),
        State("all-configs-store", "data")
    )
    def update_active_config(selected_label, all_configs):
        if not selected_label or not all_configs:
            return None
        
        for c in all_configs:
            if c.get("label") == selected_label:
                return c
                
        return None

    # RESET SAVE UI
    @app.callback(
        Output("config-label-input", "value"),
        Output("save-confirmation", "children", allow_duplicate=True),
        Output("save-button", "disabled"),
        Input("rider-dropdown", "value"),
        prevent_initial_call=True,
    )
    def reset_save_ui(rider):
        if not rider:
            return "", "", True
        return rider, "", False

    # DATE RANGE MANAGER
    @app.callback(
        Output("date-picker-range", "start_date"),
        Output("date-picker-range", "end_date"),
        Output("date-range-container", "style"),
        Input("rider-dropdown", "value"),
        Input("reset-dates-button", "n_clicks"),
        prevent_initial_call=True,
    )
    def update_dates(rider, reset_clicks):
        if not rider:
            return None, None, {"display": "none"}

        rider_df = df[df["rider_name"] == rider]
        min_date = rider_df["date"].min().strftime("%Y-%m-%d")
        max_date = rider_df["date"].max().strftime("%Y-%m-%d")

        return min_date, max_date, {"display": "block"}

    # APPLY CONFIG TO UI
    @app.callback(
        Output("signal-dropdown", "value"),
        Output("risk-threshold-slider", "value"),
        Input("rider-config-store", "data"),
        prevent_initial_call=True,
    )
    def apply_config(config):
        if config is None:
            # If empty (e.g. they changed riders and haven't selected a label yet), revert to empty state
            return [], default_risk_threshold

        return list(config["signals"].keys()), config["risk_threshold"]

    # WEIGHT SLIDERS & DIRECTION BUTTONS
    @app.callback(
        Output("weight-sliders-container", "children"),
        Input("signal-dropdown", "value"),
        State("rider-config-store", "data"),
    )
    def update_weight_sliders(selected_signals, config):

        sliders = []
        active_style = {
            "backgroundColor": "#a8d5e2",
            "fontWeight": "bold",
            "marginLeft": "5px",
            "cursor": "pointer",
        }
        default_style = {"marginLeft": "5px", "cursor": "pointer"}

        for sig in selected_signals:

            weight = 50
            direction = None

            if config and sig in config["signals"]:
                sig_data = config["signals"][sig]
                if isinstance(sig_data, dict):
                    weight = sig_data.get("weight", 50)
                    direction = sig_data.get("direction", None)
                else:
                    weight = sig_data

            up_style = active_style if direction == "up" else default_style
            down_style = active_style if direction == "down" else default_style

            sliders.append(
                html.Div(
                    [
                        # Allowing word-wrap to prevent overlap
                        html.Label(
                            f"{sig}",
                            style={
                                "width": "200px",
                                "minWidth": "200px",
                                "fontWeight": "bold",
                                "wordWrap": "break-word",
                                "paddingRight": "10px",
                            },
                        ),
                        html.Div(
                            dcc.Slider(
                                id={"type": "weight-slider", "index": sig},
                                min=0,
                                max=100,
                                step=5,
                                value=weight,
                            ),
                            style={"flexGrow": 1, "paddingRight": "10px"},
                        ),
                        html.Button(
                            "↑",
                            id={"type": "btn-up", "index": sig},
                            style=up_style,
                            title="Positive Deviation Risk",
                        ),
                        html.Button(
                            "↓",
                            id={"type": "btn-down", "index": sig},
                            style=down_style,
                            title="Negative Deviation Risk",
                        ),
                        dcc.Store(
                            id={"type": "dir-store", "index": sig}, data=direction
                        ),
                    ],
                    style={
                        "display": "flex",
                        "alignItems": "center",
                        "marginBottom": "15px",
                    },
                )
            )

        return sliders

    # TOGGLE DIRECTION BUTTONS STATE
    @app.callback(
        Output({"type": "btn-up", "index": MATCH}, "style"),
        Output({"type": "btn-down", "index": MATCH}, "style"),
        Output({"type": "dir-store", "index": MATCH}, "data"),
        Input({"type": "btn-up", "index": MATCH}, "n_clicks"),
        Input({"type": "btn-down", "index": MATCH}, "n_clicks"),
        State({"type": "dir-store", "index": MATCH}, "data"),
        prevent_initial_call=True,
    )
    def toggle_direction(up_clicks, down_clicks, current_dir):
        ctx = dash.callback_context
        if not ctx.triggered:
            raise dash.exceptions.PreventUpdate

        button_id = json.loads(ctx.triggered[0]["prop_id"].split(".")[0])
        btn_type = button_id["type"]

        if btn_type == "btn-up":
            new_dir = "up" if current_dir != "up" else None
        else:
            new_dir = "down" if current_dir != "down" else None

        active_style = {
            "backgroundColor": "#a8d5e2",
            "fontWeight": "bold",
            "marginLeft": "5px",
            "cursor": "pointer",
        }
        default_style = {"marginLeft": "5px", "cursor": "pointer"}

        up_style = active_style if new_dir == "up" else default_style
        down_style = active_style if new_dir == "down" else default_style

        return up_style, down_style, new_dir

    # GRAPH
    @app.callback(
        Output("risk-graph", "figure"),
        Input("rider-dropdown", "value"),
        Input("signal-dropdown", "value"),
        Input("risk-threshold-slider", "value"),
        Input("date-picker-range", "start_date"),
        Input("date-picker-range", "end_date"),
        Input({"type": "weight-slider", "index": dash.ALL}, "value"),
        Input({"type": "dir-store", "index": dash.ALL}, "data"),
        State({"type": "weight-slider", "index": dash.ALL}, "id"),
        State({"type": "dir-store", "index": dash.ALL}, "id"),
    )
    def update_graph(
        rider,
        selected_signals,
        risk_threshold,
        start_date,
        end_date,
        weights,
        dir_data,
        weight_ids,
        dir_ids,
    ):

        fig = go.Figure()

        if rider is None:
            return fig

        rider_df = df[df["rider_name"] == rider].copy()
        rider_df = rider_df.sort_values("date")

        # TRAIN / RACE MARKERS
        train_days = rider_df[rider_df["trainRaceToday"] == 1]

        fig.add_trace(
            go.Scatter(
                x=train_days["date"],
                y=[0] * len(train_days),
                mode="markers",
                marker=dict(symbol="triangle-up", size=12, color="blue"),
                name="Train/Race Stopped Due To Illness",
            )
        )

        # ILLNESS LINE + MARKERS (ALWAYS SHOWN)
        rider_df["avg_illness"] = rider_df[ILLNESS_COLS].mean(axis=1)

        fig.add_trace(
            go.Scatter(
                x=rider_df["date"],
                y=rider_df["avg_illness"],
                mode="lines",
                name="Avg Symptom Severity",
                line=dict(color="purple", width=3),
                line_shape="spline",
                connectgaps=True,
            )
        )

        illness_days = rider_df[rider_df["avg_illness"] > 0]

        fig.add_trace(
            go.Scatter(
                x=illness_days["date"],
                y=illness_days["avg_illness"],
                mode="markers",
                marker=dict(symbol="circle", size=9, color="orange"),
                name="Reported Symptoms",
            )
        )

        # IF NO SIGNALS SELECTED
        if len(selected_signals) == 0:
            fig.update_layout(title=rider, hovermode="x unified")
            return fig

        # RISK LOGIC
        weight_dict = {w["index"]: val / 100 for w, val in zip(weight_ids, weights)}
        dir_dict = {d["index"]: val for d, val in zip(dir_ids, dir_data)}

        # We convert the integer window (e.g., 60) to a string like '60D' (60 Days)
        # and tell pandas to calculate the window based on the "date" column
        time_window = f"{window}D"

        for sig in selected_signals:
            baseline = rider_df.rolling(window=time_window, on="date", min_periods=10)[
                sig
            ].mean()
            std = rider_df.rolling(window=time_window, on="date", min_periods=10)[
                sig
            ].std()

            rider_df[f"{sig}_dev"] = (rider_df[sig] - baseline) / std.replace(0, np.nan)

        weighted_sum_abs = 0
        weighted_sum_dir = 0
        total_weight = 0

        for sig in selected_signals:
            w = weight_dict.get(sig, 0)
            direction = dir_dict.get(sig, None)

            dev = rider_df[f"{sig}_dev"]

            # Original Logic: Absolute deviations
            weighted_sum_abs += dev.abs() * w

            # New Logic: Direction-Aware deviations
            if direction == "up":
                dir_contrib = dev.clip(lower=0)
            elif direction == "down":
                dir_contrib = (-dev).clip(lower=0)
            else:
                dir_contrib = dev.abs()

            weighted_sum_dir += dir_contrib * w
            total_weight += w

        if total_weight > 0:
            rider_df["daily_risk"] = weighted_sum_abs / total_weight
            rider_df["dir_risk"] = weighted_sum_dir / total_weight
        else:
            rider_df["daily_risk"] = np.nan
            rider_df["dir_risk"] = np.nan

        rider_df["high_risk"] = rider_df["daily_risk"] > risk_threshold
        rider_df["high_dir_risk"] = rider_df["dir_risk"] > risk_threshold

        for sig in selected_signals:
            fig.add_trace(
                go.Scatter(
                    x=rider_df["date"],
                    y=rider_df[f"{sig}_dev"],
                    mode="lines",
                    name=sig,
                    line_shape="spline",
                    connectgaps=True,
                )
            )

        # Absolute Daily Risk Line (Black Dashed)
        fig.add_trace(
            go.Scatter(
                x=rider_df["date"],
                y=rider_df["daily_risk"],
                mode="lines",
                name="Absolute Risk",
                line=dict(color="black", dash="dash", width=3),
                line_shape="spline",
                connectgaps=True,
            )
        )

        # Direction-Aware Risk Line (Red Dashed)
        fig.add_trace(
            go.Scatter(
                x=rider_df["date"],
                y=rider_df["dir_risk"],
                mode="lines",
                name="Direction-Aware Risk",
                line=dict(color="red", dash="dash", width=3),
                line_shape="spline",
                connectgaps=True,
            )
        )

        # High Risk Markers
        high = rider_df[rider_df["high_risk"]]
        fig.add_trace(
            go.Scatter(
                x=high["date"],
                y=high["daily_risk"],
                mode="markers",
                marker=dict(color="black", size=10),
                name="High Absolute Risk",
            )
        )

        # High Direction-Aware Risk Markers
        high_dir = rider_df[rider_df["high_dir_risk"]]
        fig.add_trace(
            go.Scatter(
                x=high_dir["date"],
                y=high_dir["dir_risk"],
                mode="markers",
                marker=dict(color="red", size=10),
                name="High Direction-Aware Risk",
            )
        )

        # Date filtering constraints
        if start_date and end_date:
            fig.update_xaxes(range=[start_date, end_date])
        else:
            fig.update_xaxes(
                range=[
                    rider_df["date"].min() - pd.Timedelta(days=5),
                    rider_df["date"].max() + pd.Timedelta(days=5),
                ]
            )

        fig.update_layout(
            title=rider,
            hovermode="x unified",
            yaxis_title="Deviation / Risk Score",
        )

        return fig

    # SUMMARY
    @app.callback(
        Output("parameter-summary", "children"),
        Input("rider-dropdown", "value"),
        Input("risk-threshold-slider", "value"),
        Input({"type": "weight-slider", "index": dash.ALL}, "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "id"),
    )
    def update_summary(rider, threshold, weights, weight_ids):

        if rider is None:
            return ""

        text = f"Rider: {rider} | Risk Threshold: {threshold}"

        for w, val in zip(weight_ids, weights):
            text += f" | {w['index']}: {val}"

        return text

    # SAVE
    @app.callback(
        Output("save-confirmation", "children"),
        Input("save-button", "n_clicks"),
        State("config-label-input", "value"),
        State("rider-dropdown", "value"),
        State("risk-threshold-slider", "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "id"),
        State({"type": "dir-store", "index": dash.ALL}, "data"),
        prevent_initial_call=True,
    )
    def save_parameters(
        n_clicks, config_label, rider, threshold, weights, weight_ids, dir_data
    ):

        signals_dict = {}

        for w, val, d_val in zip(weight_ids, weights, dir_data):
            signals_dict[w["index"]] = {"weight": val, "direction": d_val}

        # Extract email and coach info from the dataframe
        rider_df = df[df["rider_name"] == rider]
        rider_email = (
            str(rider_df["rider_email"].iloc[0])
            if not rider_df.empty and pd.notna(rider_df["rider_email"].iloc[0])
            else ""
        )
        coach = (
            str(rider_df["coach"].iloc[0])
            if not rider_df.empty and pd.notna(rider_df["coach"].iloc[0])
            else ""
        )
        coach_email = (
            str(rider_df["coach_email"].iloc[0])
            if not rider_df.empty and pd.notna(rider_df["coach_email"].iloc[0])
            else ""
        )

        # Default label if none provided
        final_label = config_label if config_label else f"Config {n_clicks}"

        config = {
            "label": final_label,
            "rider": rider,
            "rider_email": rider_email,
            "coach": coach,
            "coach_email": coach_email,
            "risk_threshold": threshold,
            "signals": signals_dict,
        }

        save_config(config)

        return f"Parameters saved under label: '{final_label}'."

    app.run(debug=True, port=8050)


if __name__ == "__main__":

    data_file = os.path.join("merged_data.csv")
    df = pd.read_csv(data_file)
    df = df[COLUMNS]
    df["trainRaceToday"] = df["trainRaceToday"].map(MAPPING).fillna(0).astype(int)

    interactive_rider_dashboard_normalized(df)