/* ============================================================
   皮皮的小铺子 —— 收图 H5 主应用
   Vue3 全局构建（window.Vue），无打包。
   视图：home | select | picker | success
   全部 fetch 使用相对路径 /api/...
   ============================================================ */
(function () {
  "use strict";

  var TOKEN_KEY = "pipi_order_token";
  var DRAFT_PREFIX = "pipi_draft_";
  var YEAR = 2026;
  var STYLE = "no_iamme";

  // ── order_token：首次进入生成并存 localStorage ──
  function genToken() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === "function") {
        return window.crypto.randomUUID();
      }
    } catch (e) {}
    return "t-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  }
  function getToken() {
    var t = null;
    try {
      t = localStorage.getItem(TOKEN_KEY);
    } catch (e) {}
    if (!t) {
      t = genToken();
      try {
        localStorage.setItem(TOKEN_KEY, t);
      } catch (e) {}
    }
    return t;
  }

  // ── 空白月份数据 ──
  function emptyMonth() {
    return {
      front_url: null,
      back_url: null,
      single_url: null,
      description: "",
      theme_words: "",
    };
  }
  function emptyMonths() {
    var m = {};
    for (var i = 1; i <= 12; i++) m[String(i)] = emptyMonth();
    return m;
  }

  var App = {
    components: {},
    provide: function () {
      var self = this;
      return {
        // 注入给 MonthBlock 调用的上传方法
        pipiUpload: function (file, month, slot) {
          return self.uploadPhoto(file, month, slot);
        },
        openLightbox: function (url) {
          self.lightboxUrl = url;
        },
      };
    },
    data: function () {
      return {
        view: "home", // home | select | picker | success
        orderToken: getToken(),
        submittedToken: "",
        templateType: 24, // 12 | 24
        templateMode: "classic24", // classic24 | simple12 | custom24
        year: YEAR,
        style: STYLE,
        months: emptyMonths(),
        cover: { url: null, uploading: false, preview: null },
        phone: "",
        name: "",
        calendarTitle: "",
        designRequirements: "",

        samples: { cover: null, months: {} }, // GET /api/samples 结果
        samplesLoaded: false,

        // UI
        showSubmit: false,
        submitting: false,
        lightboxUrl: null,
        toastMsg: "",
        phoneError: "",

        // 续单提示
        resumeChecked: false,

        _draftTimer: null,
        _toastTimer: null,
        _draftLifecycleHandler: null,
        _visibilityHandler: null,
        _suppressDraft: false,
      };
    },
    watch: {
      // 表单状态变化 -> 防抖写草稿
      months: { handler: "scheduleDraft", deep: true },
      cover: { handler: "scheduleDraft", deep: true },
      templateType: "scheduleDraft",
      templateMode: "scheduleDraft",
      phone: "scheduleDraft",
      name: "scheduleDraft",
      calendarTitle: "scheduleDraft",
      designRequirements: "scheduleDraft",
    },
    computed: {
      // 总图位数：24=24张，12=12张
      totalSlots: function () {
        if (this.isCustom) return 24;
        return this.templateType === 24 ? 24 : 12;
      },
      filledSlots: function () {
        if (this.isCustom) return 0;
        var n = 0;
        for (var i = 1; i <= 12; i++) {
          var m = this.months[String(i)];
          if (!m) continue;
          if (this.templateType === 24) {
            if (m.front_url) n++;
            if (m.back_url) n++;
          } else {
            if (m.single_url) n++;
          }
        }
        return n;
      },
      progressPct: function () {
        return Math.round((this.filledSlots / this.totalSlots) * 100);
      },
      // 没传满的月份数（按各自模板的图位算）
      incompleteMonths: function () {
        if (this.isCustom) return [];
        var list = [];
        for (var i = 1; i <= 12; i++) {
          var m = this.months[String(i)];
          var ok =
            this.templateType === 24
              ? !!(m.front_url && m.back_url)
              : !!m.single_url;
          if (!ok) list.push(i);
        }
        return list;
      },
      coverSampleOrLocal: function () {
        return this.cover.preview || this.samples.cover || null;
      },
      // 首页轮播图（样张里能凑出的若干张）
      homeCarousel: function () {
        var imgs = [];
        if (this.samples.cover) imgs.push(this.samples.cover);
        var ms = this.samples.months || {};
        Object.keys(ms).forEach(function (k) {
          var s = ms[k] || {};
          if (s.front) imgs.push(s.front);
          if (s.back) imgs.push(s.back);
        });
        return imgs.slice(0, 8);
      },
      phoneValid: function () {
        return /^1\d{10}$/.test(this.phone);
      },
      isCustom: function () {
        return this.templateMode === "custom24";
      },
      templateDisplayName: function () {
        if (this.templateMode === "custom24") return "好的想法创意";
        return this.templateType + " 张模板";
      },
      templateSubtitle: function () {
        if (this.templateMode === "custom24") return "帮皮皮一起长出更多模板";
        return this.templateType === 24 ? "双图全年套" : "精简送礼版";
      },
      templatePriceText: function () {
        if (this.templateMode === "custom24") return "";
        return this.templateType === 24 ? "¥129 起（双图全年）" : "¥99 起（精简版）";
      },
      startButtonText: function () {
        return this.isCustom ? "填写想法" : "开始上传";
      },
    },
    methods: {
      // ── 视图切换 ──
      goHome: function () {
        this.view = "home";
        window.scrollTo(0, 0);
      },
      goBack: function () {
        if (this.showSubmit) {
          this.closeSubmit();
          return;
        }
        if (this.view === "picker" || this.view === "custom") {
          this.view = "select";
        } else if (this.view === "select") {
          this.view = "home";
        } else {
          this.view = "home";
        }
        window.scrollTo(0, 0);
      },
      pickTemplate: function (t, mode) {
        this.templateType = t;
        this.templateMode = mode || (t === 24 ? "classic24" : "simple12");
        this.view = "select";
        window.scrollTo(0, 0);
      },
      startUpload: function () {
        this.view = this.isCustom ? "custom" : "picker";
        window.scrollTo(0, 0);
        if (!this.isCustom) this.ensureSamples();
      },

      // ── 样张 ──
      ensureSamples: function () {
        if (this.samplesLoaded) return;
        var self = this;
        fetch("/api/samples")
          .then(function (r) {
            return r.ok ? r.json() : null;
          })
          .then(function (data) {
            if (data && data.ok) {
              self.samples = {
                cover: data.cover || null,
                months: data.months || {},
              };
            }
          })
          .catch(function () {
            /* 缺图优雅降级：保持空映射 */
          })
          .finally(function () {
            self.samplesLoaded = true;
          });
      },
      sampleFor: function (month) {
        var ms = this.samples.months || {};
        var s = ms[String(month)] || {};
        return { front: s.front || null, back: s.back || null };
      },

      // ── 上传单张图 ──
      // slot: 'front'|'back'|'single'|'cover'；month: 1..12（cover 用 '0'）
      uploadPhoto: function (file, month, slot) {
        var fd = new FormData();
        fd.append("file", file);
        fd.append("order_token", this.orderToken);
        fd.append("month", slot === "cover" ? "0" : String(month));
        fd.append("slot", slot);
        return fetch("/api/upload", { method: "POST", body: fd }).then(function (r) {
          return r
            .json()
            .catch(function () {
              return { ok: false, error: "服务器返回异常" };
            })
            .then(function (j) {
              // 即便 4xx 也把 json 透传，让调用方读 error
              return j;
            });
        });
      },

      // 封面上传（选图页提供的可选位）
      triggerCover: function () {
        var ref = this.$refs.coverInput;
        if (ref) {
          ref.value = "";
          ref.click();
        }
      },
      onCoverPick: function (e) {
        var file = e.target && e.target.files && e.target.files[0];
        if (!file) return;
        var self = this;
        try {
          if (this.cover.preview) URL.revokeObjectURL(this.cover.preview);
          this.cover.preview = URL.createObjectURL(file);
        } catch (err) {
          this.cover.preview = null;
        }
        this.cover.uploading = true;
        this.uploadPhoto(file, 0, "cover")
          .then(function (res) {
            if (res && res.ok && res.url) {
              self.cover.url = res.url;
            } else {
              self.cover.preview = null;
              self.toast((res && res.error) || "封面没传上去，再试一次～");
            }
          })
          .catch(function () {
            self.cover.preview = null;
            self.toast("封面上传失败，再试一次～");
          })
          .finally(function () {
            self.cover.uploading = false;
          });
      },

      // ── 草稿：防抖写 localStorage ──
      scheduleDraft: function () {
        if (this._suppressDraft || this.view === "success") return;
        var self = this;
        if (this._draftTimer) clearTimeout(this._draftTimer);
        this._draftTimer = setTimeout(function () {
          self.saveDraft();
        }, 500);
      },
      draftKey: function () {
        return DRAFT_PREFIX + this.orderToken;
      },
      saveDraft: function () {
        if (this._suppressDraft || this.view === "success") return;
        var payload = {
          templateType: this.templateType,
          year: this.year,
          style: this.style,
          template_mode: this.templateMode,
          months: this.months,
          cover_url: this.cover.url,
          phone: this.phone,
          name: this.name,
          calendar_title: this.calendarTitle,
          design_requirements: this.designRequirements,
          savedAt: Date.now(),
        };
        try {
          localStorage.setItem(this.draftKey(), JSON.stringify(payload));
        } catch (e) {}
      },
      flushDraft: function () {
        if (this._draftTimer) {
          clearTimeout(this._draftTimer);
          this._draftTimer = null;
        }
        this.saveDraft();
      },
      installDraftGuards: function () {
        var self = this;
        this._draftLifecycleHandler = function () {
          self.flushDraft();
        };
        this._visibilityHandler = function () {
          if (document.visibilityState === "hidden") self.flushDraft();
        };
        window.addEventListener("pagehide", this._draftLifecycleHandler);
        window.addEventListener("beforeunload", this._draftLifecycleHandler);
        window.addEventListener("blur", this._draftLifecycleHandler);
        document.addEventListener("visibilitychange", this._visibilityHandler);
      },
      removeDraftGuards: function () {
        if (this._draftLifecycleHandler) {
          window.removeEventListener("pagehide", this._draftLifecycleHandler);
          window.removeEventListener("beforeunload", this._draftLifecycleHandler);
          window.removeEventListener("blur", this._draftLifecycleHandler);
        }
        if (this._visibilityHandler) {
          document.removeEventListener("visibilitychange", this._visibilityHandler);
        }
      },
      rotateOrderToken: function () {
        var t = genToken();
        try {
          localStorage.setItem(TOKEN_KEY, t);
        } catch (e) {}
        this.orderToken = t;
      },
      resetDraftStateForNextOrder: function () {
        this._suppressDraft = true;
        try {
          if (this.cover.preview) URL.revokeObjectURL(this.cover.preview);
        } catch (e) {}
        this.rotateOrderToken();
        this.months = emptyMonths();
        this.cover = { url: null, uploading: false, preview: null };
        this.templateType = 24;
        this.templateMode = "classic24";
        this.phone = "";
        this.name = "";
        this.calendarTitle = "";
        this.designRequirements = "";
        this.phoneError = "";
        this._suppressDraft = false;
      },
      loadDraft: function () {
        var raw = null;
        try {
          raw = localStorage.getItem(this.draftKey());
        } catch (e) {}
        if (!raw) return false;
        try {
          var d = JSON.parse(raw);
          if (d.templateType === 12 || d.templateType === 24) this.templateType = d.templateType;
          if (d.template_mode === "classic24" || d.template_mode === "simple12" || d.template_mode === "custom24") {
            this.templateMode = d.template_mode;
          } else {
            this.templateMode = this.templateType === 24 ? "classic24" : "simple12";
          }
          if (d.months) {
            var merged = emptyMonths();
            for (var i = 1; i <= 12; i++) {
              if (d.months[String(i)]) {
                merged[String(i)] = Object.assign(emptyMonth(), d.months[String(i)]);
              }
            }
            this.months = merged;
          }
          if (d.cover_url) this.cover.url = d.cover_url;
          if (d.phone) this.phone = d.phone;
          if (d.name) this.name = d.name;
          if (d.calendar_title) this.calendarTitle = d.calendar_title;
          if (d.design_requirements) this.designRequirements = d.design_requirements;
          return true;
        } catch (e) {
          return false;
        }
      },
      // 兜底：后端续单
      resumeFromServer: function () {
        var self = this;
        return fetch("/api/order/" + encodeURIComponent(this.orderToken))
          .then(function (r) {
            return r.ok ? r.json() : null;
          })
          .then(function (data) {
            if (data && data.ok && data.order) {
              var o = data.order;
              if (o.template_type === 12 || o.template_type === 24)
                self.templateType = o.template_type;
              if (o.template_mode === "classic24" || o.template_mode === "simple12" || o.template_mode === "custom24") {
                self.templateMode = o.template_mode;
              } else {
                self.templateMode = self.templateType === 24 ? "classic24" : "simple12";
              }
              if (o.cover_url) self.cover.url = o.cover_url;
              if (o.phone) self.phone = o.phone;
              if (o.name) self.name = o.name;
              if (o.calendar_title) self.calendarTitle = o.calendar_title;
              if (o.design_requirements) self.designRequirements = o.design_requirements;
              if (o.months) {
                var merged = emptyMonths();
                for (var i = 1; i <= 12; i++) {
                  if (o.months[String(i)]) {
                    merged[String(i)] = Object.assign(emptyMonth(), o.months[String(i)]);
                  }
                }
                self.months = merged;
              }
              return true;
            }
            return false;
          })
          .catch(function () {
            return false;
          });
      },
      // 「我的草稿」：从首页跳到选图页并恢复
      openMyDraft: function () {
        var self = this;
        var had = this.loadDraft();
        if (had) {
          this.view = "picker";
          window.scrollTo(0, 0);
          this.ensureSamples();
        } else {
          this.resumeFromServer().then(function (ok) {
            if (ok) {
              self.view = "picker";
              window.scrollTo(0, 0);
              self.ensureSamples();
            } else {
              self.toast("还没有草稿哦，先选个模板开始吧～");
            }
          });
        }
      },

      // ── 提交 ──
      openSubmit: function () {
        this.phoneError = "";
        this.showSubmit = true;
      },
      closeSubmit: function () {
        this.showSubmit = false;
      },
      buildOrderBody: function () {
        var months = {};
        if (!this.isCustom) {
          for (var i = 1; i <= 12; i++) {
            var m = this.months[String(i)];
            if (this.templateType === 24) {
              months[String(i)] = {
                front_url: m.front_url || null,
                back_url: m.back_url || null,
                description: m.description || "",
                theme_words: m.theme_words || "",
              };
            } else {
              // 12模板：单图既作正面也回填 back_url=null；single 放进 front_url
              months[String(i)] = {
                front_url: m.single_url || null,
                back_url: null,
                description: m.description || "",
                theme_words: m.theme_words || "",
              };
            }
          }
        }
        return {
          order_token: this.orderToken,
          template_type: this.templateType,
          year: this.year,
          style: this.style,
          template_mode: this.templateMode,
          phone: this.phone.trim(),
          name: this.name.trim(),
          calendar_title: this.calendarTitle.trim(),
          design_requirements: this.designRequirements.trim(),
          cover_url: this.cover.url || null,
          months: months,
        };
      },
      customSubmit: function () {
        if (!this.designRequirements.trim()) {
          this.toast("先写一点想法，皮皮才知道你想要什么～");
          return;
        }
        this.openSubmit();
      },
      confirmSubmit: function () {
        var self = this;
        this.phoneError = "";
        if (!this.phoneValid) {
          this.phoneError = "请填 11 位手机号（1 开头）";
          return;
        }
        // 没传满的温柔确认
        var miss = this.incompleteMonths;
        if (!this.isCustom && miss.length > 0) {
          var ok = window.confirm(
            "有 " + miss.length + " 个月没传满，缺图皮皮会挑默认，确定提交吗？"
          );
          if (!ok) return;
        }
        this.submitting = true;
        var body = this.buildOrderBody();
        fetch("/api/order", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        })
          .then(function (r) {
            return r
              .json()
              .catch(function () {
                return { ok: false, error: "服务器返回异常" };
              })
              .then(function (j) {
                return { status: r.status, body: j };
              });
          })
          .then(function (res) {
            if (res.body && res.body.ok) {
              var submittedKey = self.draftKey();
              self.submittedToken = self.orderToken;
              self.showSubmit = false;
              self.view = "success";
              window.scrollTo(0, 0);
              // 提交成功后清掉草稿（订单已落库，续单走 /api/order）
              try {
                localStorage.removeItem(submittedKey);
              } catch (e) {}
              // 下一单使用新 token，避免同一台手机再次下单时覆盖上一单。
              self.resetDraftStateForNextOrder();
            } else {
              var err = (res.body && res.body.error) || "提交没成功，稍后再试～";
              if (res.status === 400 && /手机号/.test(err)) {
                self.phoneError = err;
              } else {
                self.toast(err);
              }
            }
          })
          .catch(function () {
            self.toast("网络好像有点忙，提交失败了，再试一次～");
          })
          .finally(function () {
            self.submitting = false;
          });
      },

      // ── toast ──
      toast: function (msg) {
        var self = this;
        this.toastMsg = msg;
        if (this._toastTimer) clearTimeout(this._toastTimer);
        this._toastTimer = setTimeout(function () {
          self.toastMsg = "";
        }, 2600);
      },
      closeLightbox: function () {
        this.lightboxUrl = null;
      },
    },
    mounted: function () {
      // 进入应用：尝试恢复本地草稿（静默），并预取样张以便首页轮播
      this.loadDraft();
      this.ensureSamples();
      this.installDraftGuards();
    },
    beforeUnmount: function () {
      this.flushDraft();
      this.removeDraftGuards();
    },
    template: "#app-template",
  };

  var app = window.Vue.createApp(App);
  app.component("month-block", window.PipiMonthBlock);
  app.mount("#app");
})();
