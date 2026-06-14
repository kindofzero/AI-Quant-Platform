#define _CRT_SECURE_NO_WARNINGS

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

struct NgseConfig {
    double buy_threshold;
    double sell_threshold;
    double min_confidence;
    double max_spread_points;
    double atr_stop_multiple;
    double take_profit_multiple;
    double momentum_weight;
    double body_weight;
    double range_weight;
    double spread_penalty_weight;
    double model_bias;
    int loaded;
};

static NgseConfig g_config = {
    0.58,
    0.42,
    0.16,
    2500.0,
    1.8,
    2.4,
    0.95,
    0.35,
    0.18,
    0.08,
    0.05,
    0
};

static int g_last_error = 0;

static double clamp_double(double value, double low, double high) {
    if (value < low) {
        return low;
    }
    if (value > high) {
        return high;
    }
    return value;
}

static double max_double(double a, double b) {
    return a > b ? a : b;
}

static double sigmoid(double x) {
    if (x > 40.0) {
        return 1.0;
    }
    if (x < -40.0) {
        return 0.0;
    }
    return 1.0 / (1.0 + exp(-x));
}

static char* read_wide_file(const wchar_t* path) {
    if (path == NULL || path[0] == L'\0') {
        return NULL;
    }

    FILE* file = NULL;
    if (_wfopen_s(&file, path, L"rb") != 0 || file == NULL) {
        return NULL;
    }

    if (fseek(file, 0, SEEK_END) != 0) {
        fclose(file);
        return NULL;
    }

    long size = ftell(file);
    if (size <= 0) {
        fclose(file);
        return NULL;
    }

    if (fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        return NULL;
    }

    char* data = (char*)malloc((size_t)size + 1);
    if (data == NULL) {
        fclose(file);
        return NULL;
    }

    size_t read_count = fread(data, 1, (size_t)size, file);
    fclose(file);
    data[read_count] = '\0';
    return data;
}

static double json_number_or(const char* text, const char* key, double fallback) {
    if (text == NULL || key == NULL) {
        return fallback;
    }

    char quoted_key[128];
    int written = _snprintf_s(quoted_key, sizeof(quoted_key), _TRUNCATE, "\"%s\"", key);
    if (written <= 0) {
        return fallback;
    }

    const char* key_pos = strstr(text, quoted_key);
    if (key_pos == NULL) {
        return fallback;
    }

    const char* colon_pos = strchr(key_pos + strlen(quoted_key), ':');
    if (colon_pos == NULL) {
        return fallback;
    }

    const char* pos = colon_pos + 1;
    while (*pos == ' ' || *pos == '\t' || *pos == '\r' || *pos == '\n') {
        ++pos;
    }

    char* end_ptr = NULL;
    double value = strtod(pos, &end_ptr);
    if (end_ptr == pos) {
        return fallback;
    }
    return value;
}

static void load_thresholds_from_json(const char* json) {
    g_config.buy_threshold = json_number_or(json, "buy_threshold", g_config.buy_threshold);
    g_config.sell_threshold = json_number_or(json, "sell_threshold", g_config.sell_threshold);
    g_config.min_confidence = json_number_or(json, "min_confidence", g_config.min_confidence);
    g_config.max_spread_points = json_number_or(json, "max_spread_points", g_config.max_spread_points);
    g_config.atr_stop_multiple = json_number_or(json, "atr_stop_multiple", g_config.atr_stop_multiple);
    g_config.take_profit_multiple = json_number_or(json, "take_profit_multiple", g_config.take_profit_multiple);
    g_config.momentum_weight = json_number_or(json, "momentum_weight", g_config.momentum_weight);
    g_config.body_weight = json_number_or(json, "body_weight", g_config.body_weight);
    g_config.range_weight = json_number_or(json, "range_weight", g_config.range_weight);
    g_config.spread_penalty_weight = json_number_or(json, "spread_penalty_weight", g_config.spread_penalty_weight);
    g_config.model_bias = json_number_or(json, "model_bias", g_config.model_bias);
}

extern "C" __declspec(dllexport) int __stdcall NgseVersion() {
    return 100;
}

extern "C" __declspec(dllexport) int __stdcall NgseGetLastErrorCode() {
    return g_last_error;
}

extern "C" __declspec(dllexport) int __stdcall NgseLoadModel(const wchar_t* model_path) {
    char* json = read_wide_file(model_path);
    if (json == NULL || json[0] == '\0') {
        if (json != NULL) {
            free(json);
        }
        g_last_error = 1001;
        g_config.loaded = 0;
        return 0;
    }

    load_thresholds_from_json(json);
    free(json);
    g_config.loaded = 1;
    g_last_error = 0;
    return 1;
}

extern "C" __declspec(dllexport) int __stdcall NgsePredict(
    double open0,
    double high0,
    double low0,
    double close0,
    double volume0,
    double open1,
    double high1,
    double low1,
    double close1,
    double atr,
    double spread_points,
    double* out_buy_probability,
    double* out_sell_probability,
    double* out_hold_probability,
    double* out_confidence,
    double* out_sl_atr_multiple,
    double* out_tp_atr_multiple
) {
    if (!g_config.loaded) {
        g_last_error = 2001;
        return 0;
    }
    if (atr <= 0.0 || high0 <= low0) {
        g_last_error = 2002;
        return 0;
    }

    double range0 = max_double(high0 - low0, 1e-12);
    double range1 = max_double(high1 - low1, 1e-12);
    double momentum = clamp_double((close0 - close1) / atr, -4.0, 4.0);
    double body = clamp_double((close0 - open0) / range0, -1.0, 1.0);
    double prev_body = clamp_double((close1 - open1) / range1, -1.0, 1.0);
    double range_pressure = clamp_double((range0 / atr) - 1.0, -2.0, 2.0);
    double spread_penalty = clamp_double(spread_points / max_double(g_config.max_spread_points, 1.0), 0.0, 2.0);
    double volume_term = volume0 > 0.0 ? 0.02 : 0.0;

    double raw_score =
        g_config.model_bias +
        g_config.momentum_weight * momentum +
        g_config.body_weight * body +
        0.15 * prev_body +
        g_config.range_weight * range_pressure -
        g_config.spread_penalty_weight * spread_penalty +
        volume_term;

    double buy_probability = sigmoid(raw_score);
    double sell_probability = 1.0 - buy_probability;
    double confidence = fabs(buy_probability - 0.5) * 2.0;
    double hold_probability = clamp_double(1.0 - confidence, 0.0, 1.0);

    if (out_buy_probability != NULL) {
        *out_buy_probability = buy_probability;
    }
    if (out_sell_probability != NULL) {
        *out_sell_probability = sell_probability;
    }
    if (out_hold_probability != NULL) {
        *out_hold_probability = hold_probability;
    }
    if (out_confidence != NULL) {
        *out_confidence = confidence;
    }
    if (out_sl_atr_multiple != NULL) {
        *out_sl_atr_multiple = g_config.atr_stop_multiple;
    }
    if (out_tp_atr_multiple != NULL) {
        *out_tp_atr_multiple = g_config.take_profit_multiple;
    }

    g_last_error = 0;
    if (spread_points > g_config.max_spread_points) {
        return 0;
    }
    if (confidence < g_config.min_confidence) {
        return 0;
    }
    if (buy_probability >= g_config.buy_threshold) {
        return 1;
    }
    if (buy_probability <= g_config.sell_threshold) {
        return -1;
    }
    return 0;
}

