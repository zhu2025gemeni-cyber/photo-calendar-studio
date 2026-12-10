# AI 照片定制日历

把纪念照片变成可制作的手绘风日历。H5 负责收集素材，视觉装饰和日期排版分开处理。

```mermaid
flowchart LR
    A["H5 · 照片与版式偏好"] --> B["视觉素材 · 照片与参考图"]
    B -->|"可选的手绘风格处理"| D["模板合成"]
    C["年月 → 程序计算日期"] --> D
    D --> E["正面、背面与封面"]
```

- **日期交给程序**：日期和星期由 [cal_dates](tools/cal_dates.py) 计算，模板只负责排版。
- **风格留给视觉层**：参考图用于说明手绘风格，可先处理照片再合成。下方展示历史个人样张。
- **H5 先解决收图**：按月份和正反面组织素材，把照片与偏好交给制作环节。

### 历史样张

[**LSW 日历完整导出图集**](assets/lsw-calendar/README.md) · 封面与全年正反面

| 手绘风格素材 | 日期合成页 |
| --- | --- |
| <img src="assets/historical-art.jpg" width="230" alt="手绘风格历史样张"> | <img src="assets/historical-calendar.jpg" width="280" alt="日期合成历史样张"> |

## 快速运行

Python 3.10+。编辑 [合成输入](examples/order.json)，字段说明见 [配置模板](config.example.yaml)。

```bash
python3 -m pip install Pillow
python3 tools/cal_batch.py --order examples/order.json
```

收图页可在本地打开：安装 `server/requirements.txt` 后，运行 `python3 -m uvicorn server.main:app --host 127.0.0.1 --port 8000`，访问 `http://127.0.0.1:8000`。第三方字体与 Vue 的许可见 [third-party](third-party/)。
