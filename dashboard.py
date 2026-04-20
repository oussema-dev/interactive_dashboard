import os
import json
import pandas as pd
import numpy as np
import dash
from dash import dcc, html, Input, Output, State
import plotly.graph_objects as go
from config import SIGNALS, COLUMNS, MAPPING, ILLNESS_COLS


CONFIG_FILE = "athlete_parameters.json"


def load_last_rider_config(rider):

    if not os.path.exists(CONFIG_FILE):
        return None

    with open(CONFIG_FILE, "r") as f:
        configs = json.load(f)

    last = None
    for c in configs:
        if c["rider"] == rider:
            last = c

    return last


def save_config(new_config):

    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            configs = json.load(f)
    else:
        configs = []

    configs.append(new_config)

    with open(CONFIG_FILE, "w") as f:
        json.dump(configs, f, indent=2)


def interactive_rider_dashboard_normalized(df, window=60, default_risk_threshold=2.0):

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])

    illness_cols = ILLNESS_COLS

    cols_to_check = [c for c in df.columns if c not in illness_cols]
    df = df.dropna(subset=cols_to_check).reset_index(drop=True)

    df[illness_cols] = df[illness_cols].fillna(0)

    # Scale illness
    df[illness_cols] = df[illness_cols] / 5

    signals = SIGNALS
    riders = sorted(df["rider_name"].unique())

    app = dash.Dash(__name__)

    app.layout = html.Div(
        [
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
                            html.Button(
                                "Save Parameters",
                                id="save-button",
                                n_clicks=0,
                                style={"marginTop": "10px", "float": "right"},
                            ),
                            html.Div(
                                id="save-confirmation",
                                style={"marginTop": "40px", "textAlign": "right"},
                            ),
                        ],
                        style={"width": "67%", "padding": "20px"},
                    ),
                ],
                style={"display": "flex", "flexDirection": "row", "width": "100%"},
            ),
        ]
    )

    # LOAD CONFIG
    @app.callback(
        Output("rider-config-store", "data"), Input("rider-dropdown", "value")
    )
    def load_config(rider):
        if rider is None:
            return None
        return load_last_rider_config(rider)

    # APPLY CONFIG
    @app.callback(
        Output("signal-dropdown", "value"),
        Output("risk-threshold-slider", "value"),
        Input("rider-config-store", "data"),
        prevent_initial_call=True,
    )
    def apply_config(config):
        if config is None:
            return [], default_risk_threshold

        return list(config["signals"].keys()), config["risk_threshold"]

    # WEIGHT SLIDERS
    @app.callback(
        Output("weight-sliders-container", "children"),
        Input("signal-dropdown", "value"),
        State("rider-config-store", "data"),
    )
    def update_weight_sliders(selected_signals, config):

        sliders = []

        for sig in selected_signals:

            weight = 50
            if config and sig in config["signals"]:
                weight = config["signals"][sig]

            sliders.append(
                html.Div(
                    [
                        html.Label(f"{sig} Weight"),
                        dcc.Slider(
                            id={"type": "weight-slider", "index": sig},
                            min=0,
                            max=100,
                            step=5,
                            value=weight,
                        ),
                        html.Br(),
                    ]
                )
            )

        return sliders

    # GRAPH
    @app.callback(
        Output("risk-graph", "figure"),
        Input("rider-dropdown", "value"),
        Input("signal-dropdown", "value"),
        Input("risk-threshold-slider", "value"),
        Input({"type": "weight-slider", "index": dash.ALL}, "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "id"),
    )
    def update_graph(rider, selected_signals, risk_threshold, weights, weight_ids):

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
                name="Train/Race",
            )
        )

        # ILLNESS LINE + MARKERS (ALWAYS SHOWN)
        rider_df["avg_illness"] = rider_df[illness_cols].mean(axis=1)

        fig.add_trace(
            go.Scatter(
                x=rider_df["date"],
                y=rider_df["avg_illness"],
                mode="lines",
                name="Avg Illness Severity",
                line=dict(color="purple", width=3),
                line_shape="spline",
            )
        )

        illness_days = rider_df[rider_df["avg_illness"] > 0]

        fig.add_trace(
            go.Scatter(
                x=illness_days["date"],
                y=illness_days["avg_illness"],
                mode="markers",
                marker=dict(symbol="circle", size=9, color="orange"),
                name="Illness Present",
            )
        )

        # IF NO SIGNALS SELECTED
        if len(selected_signals) == 0:
            fig.update_layout(title=rider, hovermode="x unified")
            return fig

        # RISK LOGIC
        weight_dict = {w["index"]: val / 100 for w, val in zip(weight_ids, weights)}

        for sig in selected_signals:
            baseline = rider_df[sig].rolling(window=window, min_periods=10).mean()
            std = rider_df[sig].rolling(window=window, min_periods=10).std()

            rider_df[f"{sig}_dev"] = (rider_df[sig] - baseline) / std.replace(0, np.nan)

        weighted_sum = 0
        total_weight = 0

        for sig in selected_signals:
            w = weight_dict.get(sig, 0)
            weighted_sum += rider_df[f"{sig}_dev"].abs() * w
            total_weight += w

        rider_df["daily_risk"] = weighted_sum / total_weight
        rider_df["high_risk"] = rider_df["daily_risk"] > risk_threshold

        for sig in selected_signals:
            fig.add_trace(
                go.Scatter(
                    x=rider_df["date"],
                    y=rider_df[f"{sig}_dev"],
                    mode="lines",
                    name=sig,
                    line_shape="spline",
                )
            )

        fig.add_trace(
            go.Scatter(
                x=rider_df["date"],
                y=rider_df["daily_risk"],
                mode="lines",
                name="Daily Risk",
                line=dict(color="black", dash="dash", width=3),
            )
        )

        high = rider_df[rider_df["high_risk"]]

        fig.add_trace(
            go.Scatter(
                x=high["date"],
                y=high["daily_risk"],
                mode="markers",
                marker=dict(color="red", size=10),
                name="High Risk",
            )
        )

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
        State("rider-dropdown", "value"),
        State("risk-threshold-slider", "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "value"),
        State({"type": "weight-slider", "index": dash.ALL}, "id"),
        prevent_initial_call=True,
    )
    def save_parameters(n_clicks, rider, threshold, weights, weight_ids):

        signals_dict = {}

        for w, val in zip(weight_ids, weights):
            signals_dict[w["index"]] = val

        config = {"rider": rider, "risk_threshold": threshold, "signals": signals_dict}

        save_config(config)

        return "Parameters saved."

    app.run(debug=True, port=8050)


if __name__ == "__main__":

    columns = COLUMNS

    data_file = os.path.join("merged_data.csv")
    df = pd.read_csv(data_file)

    df = df[columns]

    mapping = MAPPING
    df["trainRaceToday"] = df["trainRaceToday"].map(mapping).fillna(0).astype(int)

    interactive_rider_dashboard_normalized(df)
