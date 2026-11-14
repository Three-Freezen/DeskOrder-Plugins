using System;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;
using DeskOrder.PluginApi;

namespace HelloWidget;

/// <summary>
/// 最小示例：一个显示时间 + 点击计数的桌面组件。
/// 演示了：注册组件、读取/写入每实例设置、主题色、托盘通知。
/// </summary>
public sealed class HelloPlugin : IDeskOrderPlugin
{
    IPluginHost? _host;

    public void Initialize(IPluginHost host)
    {
        _host = host;
        host.Widgets.Register(new PluginWidgetDescriptor
        {
            Id = "hello",
            DisplayName = "Hello",
            DefaultSize = new Size(300, 160),
            MinSize = new Size(180, 90),
            MaxSize = new Size(900, 600),
            CreateContent = CreateContent
        });
        host.Log.Info("hello widget registered");
    }

    public void Shutdown()
    {
        _host = null;
    }

    FrameworkElement CreateContent(PluginWidgetContext ctx)
    {
        var root = new Grid();
        var accent = new Border
        {
            Width = 4,
            HorizontalAlignment = HorizontalAlignment.Left,
            Background = ctx.Accent,
            CornerRadius = new CornerRadius(2),
            Margin = new Thickness(0, 0, 0, 0)
        };
        root.Children.Add(accent);

        var panel = new StackPanel
        {
            VerticalAlignment = VerticalAlignment.Center,
            HorizontalAlignment = HorizontalAlignment.Center,
            Margin = new Thickness(18, 8, 18, 8)
        };

        var greeting = new TextBlock
        {
            Text = ctx.Settings.Get("greeting", "Hello, DeskOrder") ?? "Hello, DeskOrder",
            FontSize = 13,
            Foreground = ctx.Foreground,
            Opacity = 0.6,
            HorizontalAlignment = HorizontalAlignment.Center
        };
        var time = new TextBlock
        {
            Text = DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture),
            FontSize = 38,
            FontWeight = FontWeights.SemiBold,
            Foreground = ctx.Foreground,
            HorizontalAlignment = HorizontalAlignment.Center
        };
        var date = new TextBlock
        {
            Text = DateTime.Now.ToString("yyyy-MM-dd dddd", CultureInfo.CurrentCulture),
            FontSize = 11,
            Foreground = ctx.Foreground,
            Opacity = 0.55,
            HorizontalAlignment = HorizontalAlignment.Center
        };
        panel.Children.Add(greeting);
        panel.Children.Add(time);
        panel.Children.Add(date);

        var clicks = int.TryParse(ctx.Settings.Get("clicks", "0"), out var n) ? n : 0;
        var counter = new Button
        {
            Content = $"clicked {clicks}×",
            FontSize = 11,
            HorizontalAlignment = HorizontalAlignment.Center,
            Margin = new Thickness(0, 8, 0, 0),
            Padding = new Thickness(10, 4, 10, 4),
            Background = Brushes.Transparent,
            BorderBrush = ctx.Accent,
            BorderThickness = new Thickness(1),
            Foreground = ctx.Foreground,
            Cursor = System.Windows.Input.Cursors.Hand
        };
        counter.Click += (_, _) =>
        {
            clicks++;
            counter.Content = $"clicked {clicks}×";
            ctx.Settings.Set("clicks", clicks.ToString(CultureInfo.InvariantCulture));
            ctx.SaveSettings();
            if (clicks % 10 == 0)
                ctx.Notify("Hello", $"Clicked {clicks} times");
        };
        panel.Children.Add(counter);

        root.Children.Add(panel);

        var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        timer.Tick += (_, _) =>
        {
            time.Text = DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture);
            date.Text = DateTime.Now.ToString("yyyy-MM-dd dddd", CultureInfo.CurrentCulture);
        };
        timer.Start();
        root.Unloaded += (_, _) => timer.Stop();

        ctx.ThemeChanged += () => { /* 重新取 ctx.Foreground 的场景；示例不缓存画刷 */ };
        return root;
    }
}
