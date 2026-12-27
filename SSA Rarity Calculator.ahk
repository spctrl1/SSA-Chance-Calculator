#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

; SSA Rarity Calculator (AutoHotkey version)
; made by spectral (spctrl - discord  45LEGEND_X - Roblox)
; Other tools: https://github.com/spctrl1   Discord: https://discord.gg/5pfySdjecR
;
; Only does maths in its own window: no hotkeys, no clicking, no files, no internet.
; (The two links at the bottom open in your browser if you click them.)
;
; "SSA or better" = the same stats with every value equal or higher, and the same passives.
; How a stat rolls (matches the wiki tables):
;     quality q = gifted bee types / 50
;     x = q + (U - q) * V          U, V random between 0 and 1
;     value = min + x * (max - min), rounded

; ---------------------------------------------------------------- game data

; name, lowest, highest. Convert Rate is in hundredths: 105 = x1.05
STATS := [["Pollen", 5, 20], ["White Pollen", 15, 70], ["Red Pollen", 15, 70], ["Blue Pollen", 15, 70]
    , ["Bee Gather Pollen", 15, 70], ["Instant Conversion", 3, 12], ["Convert Rate", 105, 125]
    , ["Bee Ability Rate", 1, 7], ["Critical Chance", 1, 7]]
PASSIVES := ["Guiding Star", "Star Shower", "Pop Star", "Gummy Star", "Scorching Star", "Star Saw"]
MAX_STATS := 5
MAX_PASSIVES := 2
COST_NORMAL := 10000000000
COST_DOUBLE := 500000000000
DEFAULT_TARGET := "63.2"        ; the chance after the average number of rolls

; ---------------------------------------------------------------- window

Rows := []                      ; one per stat: tick, box, text (last allowed text), value (last valid value)
PassiveTicks := []
PerRoll := 0                    ; chance per roll, 0 = nothing to show

Main := Gui("-MaximizeBox", "SSA Rarity Calculator")
Main.BackColor := "White"
Main.MarginX := 14, Main.MarginY := 12
Main.SetFont("s10", "Segoe UI")

Main.Add("Text", "x14 y16", "Gifted bee types found:")
GiftedList := Main.Add("DropDownList", "x170 y12 w60 Choose7", ["40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50+"])
GiftedList.OnEvent("Change", Recalculate)

StatBox := Main.Add("GroupBox", "x14 y48 w330 h296", "Stats (0 of 5)")
for i, stat in STATS {
    y := 74 + (i - 1) * 29
    row := {tick: Main.Add("CheckBox", "x28 y" y " w150 h24", stat[1])
        , box: Main.Add("Edit", "x182 y" y " w56 h24 Center Limit4 Disabled")
        , text: "", value: stat[2], index: i}
    Main.Add("Text", "x246 y" y " w92 h24 c666666 +0x200", ValueText(i, stat[2]) " to " ValueText(i, stat[3]))
    row.tick.OnEvent("Click", StatClicked.Bind(row))
    row.box.OnEvent("Change", StatTyped.Bind(row))
    row.box.OnEvent("LoseFocus", StatLeft.Bind(row))
    Rows.Push(row)
}

PassiveBox := Main.Add("GroupBox", "x14 y354 w330 h110", "Passives (0 of 2)")
for i, name in PASSIVES {
    tick := Main.Add("CheckBox", "x" (Mod(i, 2) ? 28 : 182) " y" (380 + (i - 1) // 2 * 26) " w140 h22", name)
    tick.OnEvent("Click", PassiveClicked)
    PassiveTicks.Push(tick)
}

Main.Add("GroupBox", "x14 y474 w330 h56", "Roll type")
DoubleRoll := Main.Add("Radio", "x28 y498 w160 h22 Checked", "500B (two passives)")
NormalRoll := Main.Add("Radio", "x200 y498 w130 h22", "10B (normal)")
DoubleRoll.OnEvent("Click", Recalculate)
NormalRoll.OnEvent("Click", Recalculate)

Main.Add("GroupBox", "x358 y48 w420 h296", "How rare is it?")
Main.SetFont("s20 bold c1F5FBF")
Headline := Main.Add("Text", "x372 y70 w394 h38")
Main.SetFont("s10 norm cBlack")
Summary := Main.Add("Text", "x372 y110 w394 h38")
Table := Main.Add("ListView", "x372 y154 w392 h178 NoSort NoSortHdr -Multi -E0x200 +Border", ["Part", "Chance", "Odds"])
loop MAX_STATS + 2
    Table.Add(, "", "", "")
Table.ModifyCol(1, 214), Table.ModifyCol(2, "80 Right"), Table.ModifyCol(3, "90 Right")

Main.Add("GroupBox", "x358 y354 w420 h176", "Honey planner")
Main.Add("Text", "x372 y382 w50 h22", "I want a")
TargetBox := Main.Add("Edit", "x424 y378 w60 h24 Center Limit5", DEFAULT_TARGET)
Main.Add("Text", "x490 y382 w80 h22", "% chance")
Main.SetFont("bold")
NeedText := Main.Add("Text", "x372 y408 w394 h20")
Main.SetFont("norm s9 c666666")
Main.Add("Text", "x372 y429 w394 h32", "63.2% is the default because it's your chance after the average number of rolls. You can be luckier or unluckier than that.")
Main.SetFont("s10 cBlack")
Main.Add("Text", "x372 y474 w40 h22", "I have")
HoneyBox := Main.Add("Edit", "x414 y470 w90 h24 Center Limit13", "1")
Main.Add("Text", "x510 y474 w130 h22", "quadrillion honey")
Main.Add("Text", "x650 y474 w114 h22 Right c666666", "400T = 0.4")
Main.SetFont("bold")
OddsText := Main.Add("Text", "x372 y500 w394 h20")
Main.SetFont("norm s9 c666666")
Main.Add("Text", "x14 y538 w764 h18", "made by spectral (spctrl - discord  45LEGEND_X - Roblox)")
Main.Add("Link", "x14 y557 w764 h18", 'Check out other tools here: <a href="https://github.com/spctrl1">https://github.com/spctrl1</a>     Discord: <a href="https://discord.gg/5pfySdjecR">https://discord.gg/5pfySdjecR</a>')

Target := {box: TargetBox, text: DEFAULT_TARGET, good: DEFAULT_TARGET, pattern: "^\d{0,2}(\.\d{0,2})?$", lowest: 0.01}
Honey := {box: HoneyBox, text: "1", good: "1", pattern: "^\d{0,7}(\.\d{0,5})?$", lowest: 0}
for field in [Target, Honey] {
    field.box.OnEvent("Change", PlannerTyped.Bind(field))
    field.box.OnEvent("LoseFocus", PlannerLeft.Bind(field))
}

Main.OnEvent("Close", (*) => ExitApp())
Recalculate()
Main.Show("w792 h584")

; ---------------------------------------------------------------- maths

Log1p(x) => Abs(x) < 0.00001 ? x - x * x / 2 + x * x * x / 3 : Ln(1 + x)
Expm1(x) => Abs(x) < 0.00001 ? x + x * x / 2 + x * x * x / 6 : Exp(x) - 1

ChanceAtLeast(index, value, gifted) {
    low := STATS[index][2], high := STATS[index][3]
    q := Min(gifted / 50, 1.0)
    x := (value - 0.5 - low) / (high - low)
    if (x <= 0)
        return 1.0
    if (x < q)
        return 1 - x - (q - x) * Ln((q - x) / q)
    if (x = q)
        return 1 - q
    above := x - q, width := 1 - q
    return width - above - above * Ln(width / above)
}

; Chance that the amulet's 5 stats (out of 9) include these ones
ChanceOfStats(count) {
    chance := 1.0
    loop count
        chance *= (MAX_STATS - A_Index + 1) / (STATS.Length - A_Index + 1)
    return chance
}

; 6 passives, 15 pairs, 1 in 50 chance of a second passive on a 10B roll
ChanceOfPassives(count, double) {
    if (count = 0)
        return 1.0
    if (count = 1)
        return double ? 2 / 6 : (49 / 50) * (1 / 6) + (1 / 50) * (2 / 6)
    return double ? 1 / 15 : (1 / 50) * (1 / 15)
}

RollsForChance(p, target) {
    if (p >= 1)
        return 1
    rolls := Log1p(-target) / Log1p(-p)
    return rolls > 1.0e15 ? rolls : Max(1, Ceil(rolls - 1.0e-9))
}

ChanceAfterRolls(p, rolls) => p >= 1 ? 1.0 : Min(-Expm1(rolls * Log1p(-p)), 0.99999)

; ---------------------------------------------------------------- text

Big(n) {
    static names := [[1.0e33, "decillion"], [1.0e30, "nonillion"], [1.0e27, "octillion"], [1.0e24, "septillion"]
        , [1.0e21, "sextillion"], [1.0e18, "quintillion"], [1.0e15, "quadrillion"], [1.0e12, "trillion"], [1.0e9, "billion"]]
    for item in names
        if (n >= item[1])
            return Commas(Format("{:.2f}", n / item[1])) " " item[2]
    return Commas(Format("{:.0f}", n))
}

Commas(text) {
    parts := StrSplit(text, "."), whole := parts[1], result := ""
    while (StrLen(whole) > 3)
        result := "," SubStr(whole, -3) result, whole := SubStr(whole, 1, -3)
    return whole result (parts.Length > 1 ? "." parts[2] : "")
}

OneIn(p) => "1 in " (1 / p >= 100 ? Big(1 / p) : Format("{:.3g}", 1 / p))

Percent(p) {
    value := p * 100
    if (value <= 0)
        return "0%"
    if (value < 0.000001)
        return "under 0.000001%"
    if (value > 99.99 && value < 100)
        return "over 99.99%"
    digits := value >= 1 ? 2 : 2 - Floor(Log(value))
    return RTrim(RTrim(Format("{:." digits "f}", value), "0"), ".") "%"
}

NumberText(index, value) => STATS[index][1] = "Convert Rate" ? Format("{:.2f}", value / 100) : String(value)
ValueText(index, value) => STATS[index][1] = "Convert Rate" ? "x" NumberText(index, value) : "+" value "%"

; The value typed in a stat's box, or "" while it is not (yet) one the stat can have
ReadStat(row) {
    text := row.text
    if !IsNumber(text)
        return ""
    value := Round(STATS[row.index][1] = "Convert Rate" ? text * 100 : text)
    return value >= STATS[row.index][2] && value <= STATS[row.index][3] ? value : ""
}

CanBecomeStat(index, text) {
    loop STATS[index][3] - STATS[index][2] + 1
        if (SubStr(NumberText(index, STATS[index][2] + A_Index - 1), 1, StrLen(text)) == text)
            return true
    return false
}

; ---------------------------------------------------------------- typing

; Keeps the box to text that is allowed. Deleting is always fine; bad keys are undone.
Filter(field, allowed) {
    typed := field.box.Value, text := StrReplace(typed, ",", ".")
    if !allowed(text) && !IsDeletion(field.text, text)
        text := field.text
    field.text := text
    if (text != typed) {
        field.box.Value := text
        SendMessage(0xB1, StrLen(text), StrLen(text), field.box)    ; caret to the end
    }
}

IsDeletion(old, new) {
    cut := StrLen(old) - StrLen(new)
    if (cut <= 0)
        return false
    loop StrLen(new) + 1
        if (SubStr(old, 1, A_Index - 1) SubStr(old, A_Index + cut) == new)
            return true
    return false
}

SetText(field, text) {
    field.text := text
    if (field.box.Value != text)
        field.box.Value := text
}

StatClicked(row, *) {
    row.box.Enabled := row.tick.Value
    SetText(row, row.tick.Value ? NumberText(row.index, row.value) : "")
    LimitTicks()
    Recalculate()
    if row.tick.Value {
        row.box.Focus()
        SendMessage(0xB1, 0, -1, row.box)                           ; select all, ready to type
    }
}

StatTyped(row, *) {
    if !row.tick.Value
        return
    Filter(row, CanBecomeStat.Bind(row.index))
    if (ReadStat(row) != "")
        row.value := ReadStat(row)
    Recalculate()
}

StatLeft(row, *) {
    if !row.tick.Value
        return
    if (ReadStat(row) = "" && IsNumber(row.text))
        row.value := STATS[row.index][2]                            ; too low: use the lowest
    SetText(row, NumberText(row.index, row.value))
    Recalculate()
}

PassiveClicked(*) {
    LimitTicks()
    Recalculate()
}

LimitTicks() {
    picked := 0
    for row in Rows
        picked += row.tick.Value
    for row in Rows
        row.tick.Enabled := row.tick.Value || picked < MAX_STATS
    StatBox.Text := "Stats (" picked " of " MAX_STATS ")"
    picked := 0
    for tick in PassiveTicks
        picked += tick.Value
    for tick in PassiveTicks
        tick.Enabled := tick.Value || picked < MAX_PASSIVES
    PassiveBox.Text := "Passives (" picked " of " MAX_PASSIVES ")"
}

PlannerTyped(field, *) {
    Filter(field, (text) => RegExMatch(text, field.pattern))
    ShowPlanner()
}

PlannerLeft(field, *) {
    if (IsNumber(field.text) && field.text >= field.lowest)
        field.good := field.text
    SetText(field, field.good)
    ShowPlanner()
}

; ---------------------------------------------------------------- results

Recalculate(*) {
    global PerRoll
    gifted := 39 + GiftedList.Value, double := DoubleRoll.Value
    parts := [], values := [], names := ""
    for row in Rows {
        if !row.tick.Value
            continue
        value := ReadStat(row)
        if (value = "") {
            low := STATS[row.index][2], high := STATS[row.index][3]
            return ShowNothing("Keep typing...", STATS[row.index][1] " goes from " ValueText(row.index, low) " to " ValueText(row.index, high) ".")
        }
        values.Push([STATS[row.index][1] " " ValueText(row.index, value) (value = STATS[row.index][3] ? "" : " or more")
            , ChanceAtLeast(row.index, value, gifted)])
    }
    picked := 0
    for i, tick in PassiveTicks
        if tick.Value
            picked += 1, names .= (names = "" ? "" : " + ") PASSIVES[i]
    if (values.Length = 0 && picked = 0)
        return ShowNothing("Pick your stats", "Tick the stats on your SSA, type their values, then tick its passives. You can leave out any you don't care about.")

    if values.Length
        parts.Push([values.Length = 1 ? "Rolling this stat" : "Rolling these " values.Length " stats", ChanceOfStats(values.Length)])
    parts.Push(values*)
    if picked
        parts.Push([names, ChanceOfPassives(picked, double)])
    PerRoll := 1.0
    for part in parts
        PerRoll *= part[2]

    Headline.Text := OneIn(PerRoll)
    Summary.Text := Percent(PerRoll) " per roll for this SSA or better.`n"
        . (picked = 1 && double ? "Counts any double with " names ". For a single, use 10B."
            : "Average cost: " Big((double ? COST_DOUBLE : COST_NORMAL) / PerRoll) " honey.")
    ShowTable(parts)
    ShowPlanner()
}

ShowNothing(title, text) {
    global PerRoll := 0
    Headline.Text := title
    Summary.Text := text
    ShowTable([])
    ShowPlanner()
}

ShowTable(parts) {
    loop MAX_STATS + 2 {
        if (A_Index <= parts.Length)
            Table.Modify(A_Index, , parts[A_Index][1], Percent(parts[A_Index][2]), OneIn(parts[A_Index][2]))
        else
            Table.Modify(A_Index, , "", "", "")
    }
}

ShowPlanner() {
    if !PerRoll {
        NeedText.Text := OddsText.Text := "Waiting for your stats"
        return
    }
    cost := DoubleRoll.Value ? COST_DOUBLE : COST_NORMAL
    if (IsNumber(Target.text) && Target.text > 0) {
        rolls := RollsForChance(PerRoll, Target.text / 100)
        NeedText.Text := Big(rolls) (rolls = 1 ? " roll" : " rolls") "  =  " Big(rolls * 1.0 * cost) " honey"
    } else
        NeedText.Text := "Enter a chance from 0.01 to 99.99"
    if !IsNumber(Honey.text) {
        OddsText.Text := "Enter how much honey you have"
        return
    }
    rolls := Floor(Honey.text * 1.0e15 / cost + 0.000001)
    OddsText.Text := rolls < 1 ? "Not enough for one " (DoubleRoll.Value ? "500B" : "10B") " roll"
        : Percent(ChanceAfterRolls(PerRoll, rolls)) " chance  (" Big(rolls) (rolls = 1 ? " roll)" : " rolls)")
}
