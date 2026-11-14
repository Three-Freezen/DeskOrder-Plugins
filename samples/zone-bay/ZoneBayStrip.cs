using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using DeskOrder.PluginApi;

namespace ThreeFreezen.ZoneBay;

/// <summary>
/// 原生快捷栏样式的芯片条：一颗芯片 = 42 DIP 击中区 + 28 DIP 图标，默认无底板，
/// 悬停才浮出一层很淡的白色高光并轻微放大。尺寸/间距/圆角全部由宿主给，
/// 插件不再写死 36×36。
/// </summary>
internal sealed class ZoneBayStrip : Grid
{
    readonly PluginZoneBayContext _ctx;
    readonly ScrollViewer _scroll;
    readonly StackPanel _stack;
    readonly TextBlock _empty;

    public ZoneBayStrip(PluginZoneBayContext ctx)
    {
        _ctx = ctx;
        Background = Brushes.Transparent;
        UseLayoutRounding = true;
        SnapsToDevicePixels = true;

        _scroll = new ScrollViewer
        {
            HorizontalScrollBarVisibility = ScrollBarVisibility.Hidden,
            VerticalScrollBarVisibility = ScrollBarVisibility.Hidden,
            HorizontalAlignment = HorizontalAlignment.Stretch,
            VerticalAlignment = VerticalAlignment.Center,
            Focusable = false
        };
        _stack = new StackPanel
        {
            Orientation = Orientation.Horizontal,
            VerticalAlignment = VerticalAlignment.Center,
            HorizontalAlignment = HorizontalAlignment.Left
        };
        _scroll.Content = _stack;
        Children.Add(_scroll);

        _empty = new TextBlock
        {
            Text = ctx.Loc["ZoneBay.Hint.Drag"],
            FontFamily = ctx.Ui.FontFamily,
            FontSize = 12,
            Foreground = new SolidColorBrush(Color.FromArgb(0x70, 0xFF, 0xFF, 0xFF)),
            VerticalAlignment = VerticalAlignment.Center,
            HorizontalAlignment = HorizontalAlignment.Center,
            TextAlignment = TextAlignment.Center,
            IsHitTestVisible = false
        };
        Children.Add(_empty);

        ctx.ChipsChanged += Rebuild;
        ctx.SettingsChanged += Rebuild;
        Rebuild();
    }

    void Rebuild()
    {
        bool vertical = _ctx.Bar.IsVertical;
        _stack.Orientation = vertical ? Orientation.Vertical : Orientation.Horizontal;
        _scroll.PanningMode = vertical ? PanningMode.VerticalOnly : PanningMode.HorizontalOnly;
        _scroll.HorizontalScrollBarVisibility = vertical ? ScrollBarVisibility.Disabled : ScrollBarVisibility.Hidden;
        _scroll.VerticalScrollBarVisibility = vertical ? ScrollBarVisibility.Hidden : ScrollBarVisibility.Disabled;
        _stack.HorizontalAlignment = HorizontalAlignment.Center;
        _stack.VerticalAlignment = VerticalAlignment.Center;

        var chips = _ctx.Zones.Chips;
        _stack.Children.Clear();
        _empty.Visibility = chips.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
        _scroll.Visibility = chips.Count == 0 ? Visibility.Collapsed : Visibility.Visible;

        var settings = _ctx.Bar.Settings;
        double size = settings.ChipSize;
        double gap = settings.ChipGap;
        double iconSize = settings.IconSize;
        bool chipChrome = settings.ChipFill is SolidColorBrush fill && fill.Color.A > 8;

        foreach (var chip in chips)
        {
            var border = new Border
            {
                Width = size,
                Height = size,
                CornerRadius = new CornerRadius(Math.Min(10, Math.Max(0, settings.ChipCornerRadius))),
                Background = settings.ChipFill,
                BorderBrush = chipChrome ? settings.ChipBorder : Brushes.Transparent,
                BorderThickness = new Thickness(chipChrome ? Math.Max(0, settings.ChipBorderThickness) : 0),
                Margin = vertical ? new Thickness(0, 0, 0, gap) : new Thickness(0, 0, gap, 0),
                Cursor = Cursors.Hand,
                ToolTip = chip.Name,
                Tag = chip.ZoneId,
                RenderTransformOrigin = new Point(0.5, 0.5),
                RenderTransform = new ScaleTransform(1, 1)
            };

            var image = new Image
            {
                Source = chip.Icon,
                Width = iconSize,
                Height = iconSize,
                Stretch = Stretch.Uniform,
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
                SnapsToDevicePixels = true
            };
            RenderOptions.SetBitmapScalingMode(image, BitmapScalingMode.HighQuality);
            border.Child = image;

            border.MouseEnter += (_, _) =>
            {
                border.Background = settings.ChipHoverFill;
                Animate(border, 1.08);
                _ctx.Zones.HoverEnter(chip.ZoneId, border);
            };
            border.MouseLeave += (_, _) =>
            {
                border.Background = settings.ChipFill;
                Animate(border, 1.0);
                _ctx.Zones.HoverLeave(chip.ZoneId);
            };

            // 点击 = 展开/收起；按下后移动超过 6px = 拖动（宿主接管：坞内换位 / 拖出恢复）。
            Point down = default;
            bool armed = false, moving = false;
            border.PreviewMouseLeftButtonDown += (_, e) =>
            {
                if (e.ChangedButton != MouseButton.Left) return;
                armed = true;
                moving = false;
                down = e.GetPosition(this);
            };
            border.MouseMove += (_, e) =>
            {
                if (!armed || e.LeftButton != MouseButtonState.Pressed) return;
                var p = e.GetPosition(this);
                if (Math.Abs(p.X - down.X) <= 6 && Math.Abs(p.Y - down.Y) <= 6) return;
                armed = false;
                moving = true;
                border.CaptureMouse();
                _ctx.Zones.BeginChipDrag(chip.ZoneId, border);
            };
            border.MouseLeftButtonUp += (_, e) =>
            {
                bool dragged = moving;
                armed = false;
                moving = false;
                if (dragged)
                {
                    if (border.IsMouseCaptured) border.ReleaseMouseCapture();
                    _ctx.Zones.EndChipDrag();
                    e.Handled = true;
                    return;
                }
                _ctx.Zones.Toggle(chip.ZoneId, border);
            };
            border.MouseRightButtonUp += (_, e) =>
            {
                e.Handled = true;
                // 芯片右键 = 这个分区自己的右键菜单（坞主体的右键才是坞菜单）。
                _ctx.Zones.OpenMenu(chip.ZoneId, border);
            };

            _stack.Children.Add(border);
        }
    }

    static void Animate(Border chip, double scale)
    {
        if (chip.RenderTransform is not ScaleTransform st) return;
        var dur = TimeSpan.FromMilliseconds(140);
        var ease = new CubicEase { EasingMode = EasingMode.EaseOut };
        st.BeginAnimation(ScaleTransform.ScaleXProperty, new DoubleAnimation(scale, dur) { EasingFunction = ease });
        st.BeginAnimation(ScaleTransform.ScaleYProperty, new DoubleAnimation(scale, dur) { EasingFunction = ease });
    }
}
