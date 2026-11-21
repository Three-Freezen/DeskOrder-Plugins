using System;
using System.Globalization;
using System.Threading.Tasks;
using System.Windows;
using DeskOrder.PluginApi;

namespace ToolSettingsDemo;

/// <summary>
/// 工具插件示例（API v5）：演示两个 v5 能力 ——
/// 1) 命令的本地化显示名 <see cref="PluginToolCommand.LocalizedDisplayName"/>（中/英不同）；
/// 2) 由宿主渲染的插件设置页：<c>host.Settings.Register(...)</c> 声明字段，
///    宿主负责校验、写插件级存储并对变化的字段回调 <see cref="PluginSettingsSchema.Changed"/>。
///
/// 设置值统一存在插件级存储的 <c>settings.&lt;fieldKey&gt;</c> 键下
/// （与 <see cref="IPluginHost.Storage"/> / <see cref="PluginToolContext.Settings"/> 同一份 JSON）。
/// </summary>
public sealed class ToolSettingsDemoPlugin : IDeskOrderPlugin
{
    const string SuffixKey = "suffix";
    const string UppercaseKey = "uppercase";
    const string FormatKey = "format";

    const string DefaultSuffix = " - DeskOrder";
    const string DefaultFormat = "iso";

    IPluginHost? _host;

    // 命令 / Changed 回调都读这份内存状态；Changed 里更新它，避免每次执行都重新读磁盘。
    string _suffix = DefaultSuffix;
    bool _uppercase;
    string _format = DefaultFormat;

    public void Initialize(IPluginHost host)
    {
        _host = host;
        LoadState(host.Storage);

        // API v5：注册设置 schema。字段数量 ≤ 20，Key 只允许 [a-z0-9._-]。
        host.Settings.Register(new PluginSettingsSchema
        {
            Title = PluginLocalizedText.From("时间戳设置", "Timestamp settings"),
            Changed = OnSettingChanged,
            Fields =
            {
                new PluginSettingField
                {
                    Key = SuffixKey,
                    Kind = PluginSettingKind.Text,
                    Label = PluginLocalizedText.From("时间戳后缀", "Timestamp suffix"),
                    Hint = PluginLocalizedText.From(
                        "追加到时间戳后面的文本，例如 \" - DeskOrder\"。",
                        "Text appended after the timestamp, for example \" - DeskOrder\"."),
                    DefaultValue = DefaultSuffix
                },
                new PluginSettingField
                {
                    Key = UppercaseKey,
                    Kind = PluginSettingKind.Toggle,
                    Label = PluginLocalizedText.From("复制时转大写", "Uppercase when copying"),
                    Hint = PluginLocalizedText.From(
                        "拉丁字母转成大写（中文时间格式不受影响）。",
                        "Upper-cases Latin letters (Chinese date formats are unaffected)."),
                    DefaultValue = "false"
                },
                new PluginSettingField
                {
                    Key = FormatKey,
                    Kind = PluginSettingKind.Choice,
                    Label = PluginLocalizedText.From("时间格式", "Time format"),
                    DefaultValue = DefaultFormat,
                    Choices = new System.Collections.Generic.List<PluginSettingChoice>
                    {
                        new()
                        {
                            Value = "iso",
                            Label = PluginLocalizedText.From("完整（yyyy-MM-dd HH:mm:ss）", "Full (yyyy-MM-dd HH:mm:ss)")
                        },
                        new()
                        {
                            Value = "short",
                            Label = PluginLocalizedText.From("仅时分（HH:mm）", "Time only (HH:mm)")
                        },
                        new()
                        {
                            Value = "long",
                            Label = PluginLocalizedText.From("中文长格式（yyyy年M月d日 HH:mm）", "Long date (yyyy/M/d HH:mm)")
                        }
                    }
                }
            }
        });

        // 第一条命令：v5 本地化名（宿主菜单 / 插件工具页 / 失败提示按当前语言显示）。
        host.Tools.Register(new PluginToolCommand
        {
            Id = "insert-timestamp",
            DisplayName = "插入时间戳",
            LocalizedDisplayName = PluginLocalizedText.From("插入时间戳", "Insert timestamp"),
            Description = "按设置里的格式与后缀把当前时间写到剪贴板",
            Menus = PluginToolSurface.Menus,
            Execute = InsertTimestampAsync
        });

        // 第二条命令：普通英文显示名（旧写法，宿主原样显示；证明 v3/v4 插件零改动仍可用）。
        host.Tools.Register(new PluginToolCommand
        {
            Id = "preview-settings",
            DisplayName = "Preview settings",
            Description = "把当前设置拼成一行写到剪贴板",
            Menus = PluginToolSurface.Menus,
            Execute = PreviewSettingsAsync
        });

        host.Log.Info($"tool-settings demo registered, api v{host.ApiVersion}");
    }

    public void Shutdown()
    {
        _host = null;
    }

    // ── 设置状态 ──

    /// <summary>加载时从插件级存储读一次（没有就按 schema 默认值）。</summary>
    void LoadState(IPluginStorage storage)
    {
        var suffix = storage.Get("settings." + SuffixKey, DefaultSuffix);
        _suffix = suffix ?? DefaultSuffix;
        _uppercase = string.Equals(storage.Get("settings." + UppercaseKey, "false"), "true",
            StringComparison.OrdinalIgnoreCase);
        var format = storage.Get("settings." + FormatKey, DefaultFormat);
        _format = string.IsNullOrEmpty(format) ? DefaultFormat : format!;
    }

    /// <summary>宿主保存设置后按字段回调（UI 线程）；这里同步内存状态。</summary>
    void OnSettingChanged(string key, string value)
    {
        switch (key)
        {
            case SuffixKey:
                _suffix = value;
                break;
            case UppercaseKey:
                _uppercase = string.Equals(value, "true", StringComparison.OrdinalIgnoreCase);
                break;
            case FormatKey:
                _format = value;
                break;
        }
        _host?.Log.Info($"settings changed: {key} = {value}");
    }

    // ── 命令 ──

    Task InsertTimestampAsync(PluginToolContext ctx)
    {
        // 宿主在 UI 线程调用，Clipboard 可以安全使用。
        // 先拼时间戳 + 后缀，再按设置决定是否整体转大写（中文格式不受影响）。
        var text = FormatNow() + _suffix;
        if (_uppercase) text = text.ToUpperInvariant();
        Clipboard.SetText(text);
        ctx.Settings.Set("last_insert", text);
        ctx.Notify("插入时间戳", text);
        return Task.CompletedTask;
    }

    Task PreviewSettingsAsync(PluginToolContext ctx)
    {
        // 读插件级存储的当前值：设置窗口保存后，宿主用的是同一个存储实例，这里读到的就是新值。
        var suffix = ctx.Settings.Get("settings." + SuffixKey, DefaultSuffix);
        var uppercase = ctx.Settings.Get("settings." + UppercaseKey, "false");
        var format = ctx.Settings.Get("settings." + FormatKey, DefaultFormat);
        var summary = $"suffix={suffix}; uppercase={uppercase}; format={format}";
        Clipboard.SetText(summary);
        ctx.Settings.Set("last_preview", summary);
        ctx.Notify("Preview settings", summary);
        return Task.CompletedTask;
    }

    string FormatNow() => _format switch
    {
        "short" => DateTime.Now.ToString("HH:mm", CultureInfo.InvariantCulture),
        "long" => DateTime.Now.ToString("yyyy年M月d日 HH:mm", CultureInfo.InvariantCulture),
        _ => DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture)
    };
}
