# 滤波参数模板说明

## 模板文件

| 模板 | 用途 | 对应方法 |
|---|---|---|
| `filter-series-median.json` | 一维序列中值滤波 | `cleaning/median` |
| `filter-grid-gaussian.json` | 二维网格高斯平滑滤波 | `smoothing/gaussian_grid` |

## 参数表

| 参数路径 | 类型 | 参数说明 | 适用 | 常见值/写法 |
|---|---|---|---|---|
| `mode` | string | 列选择模式，决定本次滤波处理一个字段、指定多个字段还是全部数值字段。 | 两个模板 | `single`；扩展时可用 `custom`、`all` |
| `input.path` | string | 输入 CSV 路径。 | 两个模板 | `Input/hc.csv`、`Input/hc_grid.csv` |
| `input.data_kind` | string | 输入数据形态，用于区分一维序列和二维网格。 | 两个模板 | 一维写 `series`；二维写 `grid` |
| `input.value_column` | string | 要滤波的数值字段名。 | `mode=single` | 一维示例 `plot_value`；二维示例 `value` |
| `input.columns.x` | string/object/integer | 二维网格的 x 坐标字段映射。 | 二维网格模板 | `"x"`、`{"header": "x"}`、`{"index": 0}`、`{"number": 1}` |
| `input.columns.y` | string/object/integer | 二维网格的 y 坐标字段映射。 | 二维网格模板 | `"y"`、`{"header": "y"}`、`{"index": 1}`、`{"number": 2}` |
| `output.path` | string | 输出 CSV 路径。 | 两个模板 | `Output/aeromagnetic_tools/filtering/series_median.csv`、`Output/aeromagnetic_tools/filtering/grid_gaussian.csv` |
| `steps` | array | 滤波步骤列表，按顺序执行。 | 两个模板 | `[{"category": "...", "method": "...", "options": {...}}]` |
| `steps[].category` | string | 滤波类别。 | 两个模板 | 一维中值滤波写 `cleaning`；二维高斯平滑写 `smoothing` |
| `steps[].method` | string | 具体滤波方法。 | 两个模板 | 一维中值滤波写 `median`；二维高斯平滑写 `gaussian_grid` |
| `steps[].options.kernel_size` | integer | 中值滤波窗口大小，必须为正奇数。 | 一维中值滤波模板 | `3`、`5`、`7` |
| `steps[].options.sigma` | number | 高斯平滑标准差，值越大平滑越强，必须大于 0。 | 二维高斯平滑模板 | `1.0`、`1.5`、`2.0` |

## 扩展写法

| 参数路径 | 类型 | 参数说明 | 适用 | 常见值/写法 |
|---|---|---|---|---|
| `input.value_columns` | array/string | 指定多字段或全部数值字段。 | 多列/全数值列扩展 | `["mag_a", "mag_b"]`、`"all_numeric"` |
| `column_index_base` | integer | 裸整数列号的起始基准。 | 使用整数列选择时 | `0` 表示 0-based；`1` 表示 1-based |
| `column_match.strip` | boolean | 匹配表头前是否去除首尾空白。 | 表头匹配扩展 | `true` |
| `column_match.case_sensitive` | boolean | 表头匹配是否区分大小写。 | 表头匹配扩展 | `true`、`false` |

## 可选方法

| 参数路径 | 类型 | 参数说明 | 适用 | 常见值/写法 |
|---|---|---|---|---|
| `steps[].category` + `steps[].method` | string pair | 按数值范围保留记录，超出范围的行会被过滤掉。 | 一维序列，`input.data_kind=series` | `cleaning` + `value_range` |
| `steps[].category` + `steps[].method` | string pair | 一维中值滤波，用局部窗口中值替换尖峰。 | 一维序列，`input.data_kind=series` | `cleaning` + `median` |
| `steps[].category` + `steps[].method` | string pair | Hampel 异常值滤波，用局部中位数和 MAD 判断并替换异常点。 | 一维序列，`input.data_kind=series` | `cleaning` + `hampel` |
| `steps[].category` + `steps[].method` | string pair | 小波去噪，对一维序列做小波分解和阈值收缩。 | 一维序列，`input.data_kind=series` | `cleaning` + `wavelet_denoise` |
| `steps[].category` + `steps[].method` | string pair | Savitzky-Golay 平滑，用多项式窗口平滑一维序列。 | 一维序列，`input.data_kind=series` | `smoothing` + `savgol` |
| `steps[].category` + `steps[].method` | string pair | Butterworth 频率滤波，支持低通、高通和带通。 | 一维序列，`input.data_kind=series` | `frequency` + `butterworth` |
| `steps[].category` + `steps[].method` | string pair | 二维高斯平滑，对 x/y 网格值矩阵做高斯滤波。 | 二维网格，`input.data_kind=grid` | `smoothing` + `gaussian_grid` |
| `steps[].category` + `steps[].method` | string pair | 二维网格中值滤波，用邻域中值清理局部尖点。 | 二维网格，`input.data_kind=grid` | `smoothing` + `median_grid` |

## 一维方法参数

| 参数路径 | 类型 | 参数说明 | 适用 | 常见值/写法 |
|---|---|---|---|---|
| `steps[].options.min_value` | number/null | 保留大于等于该值的记录；为空表示不设下限。 | `cleaning/value_range` | `-1000`、`0`、`null` |
| `steps[].options.max_value` | number/null | 保留小于等于该值的记录；为空表示不设上限。 | `cleaning/value_range` | `1000`、`50000`、`null` |
| `steps[].options.kernel_size` | integer | 一维中值滤波窗口大小，必须为正奇数。 | `cleaning/median` | `3`、`5`、`7` |
| `steps[].options.window_size` | integer | Hampel 滤波窗口大小，必须为正奇数。 | `cleaning/hampel` | `5`、`7`、`11` |
| `steps[].options.n_sigmas` | number | Hampel 异常判定阈值倍数，必须大于 0。 | `cleaning/hampel` | `3.0`、`4.0` |
| `steps[].options.wavelet` | string | 小波基名称。 | `cleaning/wavelet_denoise` | `db4`、`db6`、`sym4` |
| `steps[].options.level` | integer/null | 小波分解层数；为空时由 PyWavelets 自动确定。 | `cleaning/wavelet_denoise` | `null`、`2`、`3` |
| `steps[].options.threshold_scale` | number | 小波阈值缩放系数，必须大于 0。 | `cleaning/wavelet_denoise` | `1.0`、`1.5`、`2.0` |
| `steps[].options.mode` | string | 小波阈值收缩模式。 | `cleaning/wavelet_denoise` | `soft`、`hard` |
| `steps[].options.window_length` | integer | Savitzky-Golay 平滑窗口长度，必须为正奇数，且不能超过输入长度。 | `smoothing/savgol` | `7`、`9`、`11` |
| `steps[].options.polyorder` | integer | Savitzky-Golay 多项式阶数，必须小于 `window_length`。 | `smoothing/savgol` | `2`、`3` |
| `steps[].options.filter_type` | string | Butterworth 滤波类型。 | `frequency/butterworth` | `lowpass`、`highpass`、`bandpass` |
| `steps[].options.cutoff` | number/array | 截止频率；带通时写 `[low, high]`，且必须低于 Nyquist 频率。 | `frequency/butterworth` | `0.1`、`[0.05, 0.2]` |
| `steps[].options.sample_rate` | number | 采样率，必须大于 0。 | `frequency/butterworth` | `1.0`、`10.0` |
| `steps[].options.order` | integer | Butterworth 滤波器阶数，必须大于 0。 | `frequency/butterworth` | `4`、`6` |

## 二维方法参数

| 参数路径 | 类型 | 参数说明 | 适用 | 常见值/写法 |
|---|---|---|---|---|
| `steps[].options.sigma` | number | 高斯平滑标准差，值越大平滑越强，必须大于 0。 | `smoothing/gaussian_grid` | `1.0`、`1.5`、`2.0` |
| `steps[].options.kernel_size` | integer | 二维网格中值滤波窗口大小，必须为正奇数。 | `smoothing/median_grid` | `3`、`5`、`7` |
