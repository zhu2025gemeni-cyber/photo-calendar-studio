/* ============================================================
   MonthBlock —— 单月卡片（展示 / 上传 / 描述 三区）
   全局组件对象，挂到 window.PipiMonthBlock，由 app.js 用
   app.component('month-block', window.PipiMonthBlock) 注册。

   props:
     month        Number  1..12
     templateType Number  12 | 24
     modelValue   Object  { front_url, back_url, single_url, description }
     sample       Object  { front, back }（该月样张，可能为 null 字段）
   注入（父级 provide）：
     pipiUpload(file, month, slot) -> Promise<{ok,url,...}>
     openLightbox(url)
   事件：
     update:modelValue  上抛整月数据对象
   ============================================================ */
(function () {
  "use strict";

  var CHIPS = ["#拍摄地点", "#背后含义", "#第一次", "#送给谁", "#想画什么", "#不要遮挡哪里"];
  var MONTH_THEME_WORDS = {
    1: "岁岁苹安",
    2: "莓有烦恼",
    3: "投桃报李",
    4: "柿柿顺心",
    5: "停止蕉绿",
    6: "无柚无虑",
    7: "富得牛油",
    8: "平步青云",
    9: "橙风破浪",
    10: "大橘大利",
    11: "莓得我心",
    12: "顺顺荔荔",
  };

  window.PipiMonthBlock = {
    name: "MonthBlock",
    props: {
      month: { type: Number, required: true },
      templateType: { type: Number, default: 24 },
      modelValue: {
        type: Object,
        default: function () {
          return {
            front_url: null,
            back_url: null,
            single_url: null,
            description: "",
            theme_words: "",
          };
        },
      },
      sample: {
        type: Object,
        default: function () {
          return { front: null, back: null };
        },
      },
    },
    emits: ["update:modelValue"],
    inject: ["pipiUpload", "openLightbox"],
    data: function () {
      return {
        chips: CHIPS,
        sampleTab: "front", // 24模板展示区：front | back
        showExamples: false,
        // 每个 slot 的状态： idle | uploading | done
        upState: { front: "idle", back: "idle", single: "idle" },
        // 本地缩略图（URL.createObjectURL），用于即时显示
        preview: { front: null, back: null, single: null },
      };
    },
    computed: {
      is24: function () {
        return Number(this.templateType) === 24;
      },
      // 该月已上传图位数
      filled: function () {
        if (this.is24) {
          return (this.modelValue.front_url ? 1 : 0) + (this.modelValue.back_url ? 1 : 0);
        }
        return this.modelValue.single_url ? 1 : 0;
      },
      total: function () {
        return this.is24 ? 2 : 1;
      },
      countDone: function () {
        return this.filled === this.total;
      },
      // 展示区当前样张图
      currentSample: function () {
        var s = this.sample || {};
        if (!this.is24) return s.front || null; // 12模板：单图位用 front 样张
        return this.sampleTab === "front" ? s.front || null : s.back || null;
      },
      hasAnySample: function () {
        var s = this.sample || {};
        return !!(s.front || s.back);
      },
      samplePlaceholder: function () {
        if (!this.is24) return "样张准备中";
        return this.sampleTab === "front" ? "正面横图样张准备中" : "背面竖图样张准备中";
      },
      isBackTextMode: function () {
        return this.is24 && this.sampleTab === "back";
      },
      defaultThemeWords: function () {
        return MONTH_THEME_WORDS[this.month] || "";
      },
      themePreview: function () {
        return (this.modelValue.theme_words || "").trim() || this.defaultThemeWords;
      },
      themeCharCount: function () {
        return (this.modelValue.theme_words || "").trim().length;
      },
    },
    methods: {
      // 把数据上抛（保持 contract 形状）
      emitUpdate: function (patch) {
        var next = Object.assign(
          {
            front_url: null,
            back_url: null,
            single_url: null,
            description: "",
            theme_words: "",
          },
          this.modelValue,
          patch
        );
        this.$emit("update:modelValue", next);
      },
      onDescInput: function (e) {
        this.emitUpdate({ description: e.target.value });
      },
      onThemeInput: function (e) {
        this.emitUpdate({ theme_words: e.target.value });
      },
      resetThemeWords: function () {
        this.emitUpdate({ theme_words: "" });
      },
      addChip: function (word) {
        var cur = this.modelValue.description || "";
        var sep = cur && !/[\s，,、]$/.test(cur) ? " " : "";
        this.emitUpdate({ description: cur + sep + word.replace(/^#/, "") + " " });
      },
      slotToUrlKey: function (slot) {
        if (slot === "front") return "front_url";
        if (slot === "back") return "back_url";
        return "single_url";
      },
      triggerFile: function (slot) {
        var ref = this.$refs["file_" + slot];
        if (ref) ref.value = ""; // 允许重复选同一文件
        if (ref) ref.click();
      },
      onPick: function (slot, e) {
        var file = e.target && e.target.files && e.target.files[0];
        if (!file) return;
        this.doUpload(slot, file);
      },
      doUpload: function (slot, file) {
        var self = this;
        // 即时本地缩略图
        try {
          if (this.preview[slot]) URL.revokeObjectURL(this.preview[slot]);
          this.preview[slot] = URL.createObjectURL(file);
        } catch (err) {
          this.preview[slot] = null;
        }
        this.upState[slot] = "uploading";
        var monthArg = this.month;
        this.pipiUpload(file, monthArg, slot)
          .then(function (res) {
            if (res && res.ok && res.url) {
              var patch = {};
              patch[self.slotToUrlKey(slot)] = res.url;
              self.emitUpdate(patch);
              self.upState[slot] = "done";
            } else {
              self.upState[slot] = "idle";
              self.preview[slot] = null;
              alert((res && res.error) || "上传没成功，再试一次好吗～");
            }
          })
          .catch(function () {
            self.upState[slot] = "idle";
            self.preview[slot] = null;
            alert("网络好像有点忙，照片没传上去，再试一次～");
          });
      },
      // 已有 url 但本地无 preview（续单回填）时，展示区用 done 态文字占位
      isDone: function (slot) {
        if (this.upState[slot] === "done") return true;
        return !!this.modelValue[this.slotToUrlKey(slot)];
      },
      zoomSample: function () {
        if (this.currentSample && this.openLightbox) this.openLightbox(this.currentSample);
      },
    },
    beforeUnmount: function () {
      var self = this;
      ["front", "back", "single"].forEach(function (s) {
        if (self.preview[s]) {
          try { URL.revokeObjectURL(self.preview[s]); } catch (e) {}
        }
      });
    },
    template: [
      '<section class="mb">',
      // ── 月标题 + 张数 ──
      '  <div class="mb-head">',
      '    <span class="mb-month title-font">{{ month }} 月</span>',
      '    <span class="mb-count" :class="{ done: countDone }">{{ filled }}/{{ total }} 张</span>',
      "  </div>",

      // ── ① 展示区（样张） ──
      '  <div class="mb-sample">',
      '    <div v-if="is24" class="mb-tabs">',
      '      <button type="button" class="mb-tab" :class="{active: sampleTab===\'front\'}" @click="sampleTab=\'front\'">正面·横图</button>',
      '      <button type="button" class="mb-tab" :class="{active: sampleTab===\'back\'}" @click="sampleTab=\'back\'">背面·竖图</button>',
      "    </div>",
      '    <div class="mb-sample-frame">',
      '      <img v-if="currentSample" :src="currentSample" :alt="month + \'月样张\'" @click="zoomSample" loading="lazy">',
      '      <div v-else class="mb-sample-ph">{{ samplePlaceholder }}</div>',
      "    </div>",
      '    <p v-if="currentSample" class="mb-sample-cap">点图可放大看 · 这是皮皮手绘成品示意</p>',
      "  </div>",

      // ── ② 上传区 ──
      // 24 模板：按当前 tab 展示对应上传位
      '  <div v-if="is24" class="mb-uploads single">',
      '    <div v-if="sampleTab===\'front\'" class="up-slot single">',
      '      <div class="up-box" :class="{ \'has-img\': isDone(\'front\') }" @click="triggerFile(\'front\')">',
      '        <template v-if="upState.front===\'uploading\'"><span class="up-spin">上传中…</span></template>',
      '        <template v-else-if="isDone(\'front\')">',
      '          <img v-if="preview.front" :src="preview.front" alt="正面预览">',
      '          <div v-else class="up-spin">已上传 ✓</div>',
      '          <span class="up-check">✓</span>',
      '          <button type="button" class="up-replace" @click.stop="triggerFile(\'front\')">替换</button>',
      "        </template>",
      "        <template v-else>",
      '          <span class="up-ico">🖼️</span>',
      '          <span class="up-label">横图 · 做正面</span>',
      '          <span class="up-hint">点这里选照片</span>',
      "        </template>",
      "      </div>",
      '      <input ref="file_front" class="hidden-file" type="file" accept="image/*" @change="onPick(\'front\', $event)">',
      "    </div>",
      '    <div v-else class="up-slot single">',
      '      <div class="up-box" :class="{ \'has-img\': isDone(\'back\') }" @click="triggerFile(\'back\')">',
      '        <template v-if="upState.back===\'uploading\'"><span class="up-spin">上传中…</span></template>',
      '        <template v-else-if="isDone(\'back\')">',
      '          <img v-if="preview.back" :src="preview.back" alt="背面预览">',
      '          <div v-else class="up-spin">已上传 ✓</div>',
      '          <span class="up-check">✓</span>',
      '          <button type="button" class="up-replace" @click.stop="triggerFile(\'back\')">替换</button>',
      "        </template>",
      "        <template v-else>",
      '          <span class="up-ico">📷</span>',
      '          <span class="up-label">竖图 · 做背面</span>',
      '          <span class="up-hint">点这里选照片</span>',
      "        </template>",
      "      </div>",
      '      <input ref="file_back" class="hidden-file" type="file" accept="image/*" @change="onPick(\'back\', $event)">',
      "    </div>",
      "  </div>",
      // 12 模板：一个 input
      '  <div v-else class="mb-uploads single">',
      '    <div class="up-slot single">',
      '      <div class="up-box" :class="{ \'has-img\': isDone(\'single\') }" @click="triggerFile(\'single\')">',
      '        <template v-if="upState.single===\'uploading\'"><span class="up-spin">上传中…</span></template>',
      '        <template v-else-if="isDone(\'single\')">',
      '          <img v-if="preview.single" :src="preview.single" alt="本月照片预览">',
      '          <div v-else class="up-spin">已上传 ✓</div>',
      '          <span class="up-check">✓</span>',
      '          <button type="button" class="up-replace" @click.stop="triggerFile(\'single\')">替换</button>',
      "        </template>",
      "        <template v-else>",
      '          <span class="up-ico">📷</span>',
      '          <span class="up-label">上传本月照片</span>',
      '          <span class="up-hint">点这里选照片</span>',
      "        </template>",
      "      </div>",
      '      <input ref="file_single" class="hidden-file" type="file" accept="image/*" @change="onPick(\'single\', $event)">',
      "    </div>",
      "  </div>",

      // ── ③ 描述区 ──
      '  <div class="mb-desc">',
      '    <template v-if="isBackTextMode">',
      '      <div class="theme-copy">',
      '        <span>背面四个字</span>',
      '        <b>{{ themePreview }}</b>',
      "      </div>",
      '      <input class="input theme-input" type="text" maxlength="8" :value="modelValue.theme_words" @input="onThemeInput" :placeholder="\'默认：\' + defaultThemeWords + \'，也可以自己写四个字\'">',
      '      <div class="theme-tools">',
      '        <span>留空使用本月默认，当前默认是 {{ defaultThemeWords }}</span>',
      '        <button type="button" class="linklike" v-if="modelValue.theme_words" @click="resetThemeWords">恢复默认</button>',
      "      </div>",
      '      <p class="mb-desc-note" :class="{ warn: themeCharCount && themeCharCount !== 4 }">建议四个字，会做成背面照片上的立体题字。</p>',
      "    </template>",
      '    <template v-else>',
      "      <textarea class=\"textarea\" :value=\"modelValue.description\" @input=\"onDescInput\" placeholder=\"在哪拍的？背后有什么故事？是不是第一次约会/纪念日？想画点什么？\"></textarea>",
      '      <div class="chips">',
      '        <button type="button" class="chip" v-for="w in chips" :key="w" @click="addChip(w)">{{ w }}</button>',
      "      </div>",
      '      <span class="ex-toggle" @click="showExamples = !showExamples">{{ showExamples ? "收起示例" : "看示例" }}</span>',
      '      <div v-if="showExamples" class="examples">',
      "        例：「去年三亚海边拍的，我们第一次旅行，想在角落画两只小海鸥，别遮住她的脸。」",
      "      </div>",
      '      <p class="mb-desc-note">可不写，留空就由皮皮按默认制作。</p>',
      "    </template>",
      "  </div>",
      "</section>",
    ].join("\n"),
  };
})();
