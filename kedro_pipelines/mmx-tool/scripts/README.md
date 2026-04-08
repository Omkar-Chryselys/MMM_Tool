# 📋 Interactive Parameter Generator - Complete Index

## 🎯 Start Here

Welcome! This is your complete guide to using the Interactive Parameter Generator for the MMX Tool.

### **Just want to run it?**
```bash
python scripts/interactive_parameter_generator.py
```

Or double-click: `scripts/run_parameter_generator.bat` (Windows)

---

## 📚 Documentation Guide

### 👤 I'm a **First-Time User**
Start with: **[QUICK_START.md](QUICK_START.md)** ⏱️ 2 minutes
- How to run the program
- Example session walkthrough
- Basic tips

---

### 👨‍💻 I'm a **Developer/Power User**
Start with: **[SETUP_GUIDE.md](SETUP_GUIDE.md)** ⏱️ 10 minutes
- Technical overview
- File structure
- Workflow diagram
- Advanced usage

---

### 📖 I need **Detailed Documentation**
Start with: **[INTERACTIVE_PARAMETER_GENERATOR_README.md](INTERACTIVE_PARAMETER_GENERATOR_README.md)** ⏱️ 30 minutes
- Complete feature list
- Step-by-step walkthrough
- Best practices
- Troubleshooting
- Examples by industry

---

### 📊 I need **Parameter Reference**
Start with: **[PARAMETER_REFERENCE_CARD.md](PARAMETER_REFERENCE_CARD.md)** ⏱️ 5 minutes
- What each parameter means
- Recommended values
- Decision matrices
- Industry examples

---

## 🗂️ File Structure

```
mmx-tool/scripts/
│
├── 🐍 APPLICATION
│   └── interactive_parameter_generator.py        Main program (600+ lines)
│
├── 🚀 LAUNCHERS
│   ├── run_parameter_generator.bat              Windows one-click launcher
│   └── (bash launcher can be created if needed)
│
├── 📖 DOCUMENTATION
│   ├── README.md ← You are here
│   ├── QUICK_START.md                           ⏱️  2 min - Get started quickly
│   ├── SETUP_GUIDE.md                           ⏱️ 10 min - Technical overview
│   ├── INTERACTIVE_PARAMETER_GENERATOR_README.md ⏱️ 30 min - Complete guide
│   └── PARAMETER_REFERENCE_CARD.md              ⏱️  5 min - Parameter meanings
│
└── 📄 CONFIGURATION
    └── conf/base/parameters_generated_promotional_data.yml
                                                   Sample config file
```

---

## 🚀 Getting Started (3 Steps)

### Step 1: Open Terminal
```bash
cd "c:\Users\YourName\Documents\market mix models\Marketing_mix_Tool\mmx-tool"
```

### Step 2: Run the Program
```bash
python scripts/interactive_parameter_generator.py
```

### Step 3: Follow the Prompts
The program guides you through 8 simple steps!

---

## 💡 Common Scenarios

### Scenario 1: "I have a new Excel file and need parameters"
1. Read: **QUICK_START.md** (2 min)
2. Run: `python scripts/interactive_parameter_generator.py`
3. Reference: **PARAMETER_REFERENCE_CARD.md** while running

---

### Scenario 2: "I want to understand all the parameters"
1. Read: **PARAMETER_REFERENCE_CARD.md** (5 min)
2. Read: **INTERACTIVE_PARAMETER_GENERATOR_README.md** (30 min)
3. Check: Industry examples section

---

### Scenario 3: "I need to set up parameter generation for my team"
1. Read: **SETUP_GUIDE.md** (10 min)
2. Review: **INTERACTIVE_PARAMETER_GENERATOR_README.md**
3. Share: This index file with your team

---

### Scenario 4: "Something went wrong"
1. Check: **QUICK_START.md** troubleshooting section
2. Check: **INTERACTIVE_PARAMETER_GENERATOR_README.md** troubleshooting section
3. Verify: Python and dependencies installed

---

## 📋 Feature Checklist

The interactive program helps you configure:

- ✅ **Core Columns**: ID, Month, Target, Territory
- ✅ **Channels**: Marketing/promotional activities
- ✅ **Metrics**: Additional tracking metrics
- ✅ **Features**: Model transformations (adstock, saturation, etc.)
- ✅ **Parameters**: 
  - Adstock lambda (0-1)
  - Saturation alpha (0-1)
  - Cost assumptions
- ✅ **Train/Test Split**: Date for data splitting
- ✅ **Output**: YAML file generation

---

## 🎓 Learning Resources

### For Beginners
| Resource | Time | What You'll Learn |
|----------|------|-------------------|
| QUICK_START.md | 2 min | How to run the program |
| Program prompts | 5-10 min | Interactive guidance |
| PARAMETER_REFERENCE_CARD.md | 5 min | What parameters mean |

### For Intermediate Users
| Resource | Time | What You'll Learn |
|----------|------|-------------------|
| INTERACTIVE_PARAMETER_GENERATOR_README.md | 30 min | Complete features |
| Examples section | 10 min | Industry-specific configs |
| Best practices section | 5 min | How to set optimal values |

### For Advanced Users
| Resource | Time | What You'll Learn |
|----------|------|-------------------|
| SETUP_GUIDE.md | 10 min | Technical architecture |
| Source code | 30 min | Implementation details |
| Programmatic usage | 15 min | Custom workflows |

---

## 🔍 Quick Reference

### Parameter Values

**Adstock Lambda (0-1)**
- 0.1-0.3: Quick response (digital ads, email)
- 0.4-0.6: Moderate (standard channels)
- 0.7-0.9: Long effect (TV, brand building)

**Saturation Alpha (0-1)**
- 0.3-0.5: Low saturation (room to grow)
- 0.6-0.7: Moderate (standard)
- 0.8-1.0: High saturation (limited scalability)

**Cost Assumptions**
- Spend channels: Use 1.0
- Volume channels: Multiply by unit cost
- Examples: Email=$2, Call=$15, Impression=$0.01

---

## 📞 Support Resources

### Problem: "File not found"
→ Use absolute path: `C:\Users\Name\Documents\file.xlsx`

### Problem: "No columns appear"
→ Check file format (must be .xlsx or .csv)

### Problem: "Python not found"
→ Install Python 3.7+ and add to PATH

### Problem: "ModuleNotFoundError"
→ Install: `pip install pandas openpyxl pyyaml`

**More help:** See troubleshooting sections in documentation

---

## 🎯 Workflow Diagram

```
┌─────────────────────────────────────────────────────┐
│        Interactive Parameter Generator             │
└─────────────────────────────────────────────────────┘
              ↓
        [Load Data File]
              ↓
   ┌──────────────────────────┐
   │  Select Core Columns:    │
   │  • ID Column             │
   │  • Month Column          │
   │  • Target Column         │
   │  • Territory (optional)  │
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Select Channels         │
   │  (1+ promotional columns)│
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Select Metrics          │
   │  (optional, additional)  │
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Configure Features      │
   │  • Adstock               │
   │  • Saturation            │
   │  • Transformations       │
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Set Parameter Values:   │
   │  • Adstock Lambda        │
   │  • Saturation Alpha      │
   │  • Cost Assumptions      │
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Configure Train/Test    │
   │  Split Date              │
   └──────────────────────────┘
              ↓
   ┌──────────────────────────┐
   │  Preview All Settings    │
   │  (review before saving)  │
   └──────────────────────────┘
              ↓
    ✅ GENERATE YAML FILE
              ↓
    📄 Use with Kedro Pipeline
```

---

## ⚡ Quick Commands

### Run program
```bash
python scripts/interactive_parameter_generator.py
```

### Run with Windows batch file
```bash
scripts/run_parameter_generator.bat
```

### Check if dependencies are installed
```bash
python -c "import pandas, yaml; print('✅ Dependencies OK')"
```

### Install dependencies
```bash
pip install pandas openpyxl pyyaml
```

---

## 📊 What Gets Generated

A YAML file like this:

```yaml
ID_column: NPI
month_column: YM_Date
territory_column: Territory_ID
target_col: Sales
channel_cols:
  - Calls
  - Email_Open
  - Digital_Impr
  - TRx
  - Spend_USD
model_features:
  - Calls_adstock
  - Email_Open_adstock
  - Digital_Impr_adstock
  - TRx_adstock
  - Spend_USD_adstock
adstock_lambda:
  Calls: 0.6
  Email_Open: 0.4
  Digital_Impr: 0.5
  TRx: 0.7
  Spend_USD: 0.5
saturation_alpha:
  Calls: 0.6
  Email_Open: 0.5
  Digital_Impr: 0.7
  TRx: 0.8
  Spend_USD: 0.7
promo_cost_assumptions:
  Calls: 15.0
  Email_Open: 2.0
  Digital_Impr: 0.005
  TRx: 5.0
  Spend_USD: 1.0
time_split: '2024-02-01'
```

---

## ✨ Key Features

✅ **Step-by-step guidance** - Easy to follow prompts
✅ **Data validation** - Automatically detects column types
✅ **Smart defaults** - Press Enter to accept suggestions
✅ **Multi-select** - Choose multiple channels easily
✅ **Preview before save** - Review all choices
✅ **YAML export** - Ready to use with Kedro
✅ **Error handling** - Helpful error messages
✅ **Windows support** - One-click launcher included

---

## 🎉 Success Indicators

You'll know it's working when:
1. ✅ Program starts with welcome message
2. ✅ File loads successfully
3. ✅ All 8 steps complete
4. ✅ Preview shows your selections
5. ✅ YAML file saves to conf/base/
6. ✅ File is readable and valid YAML

---

## 🔄 Next Steps After Running

1. **Review** the generated YAML file
2. **Verify** column names are correct
3. **Validate** parameter values make sense
4. **Use** with your Kedro pipeline:
   ```bash
   kedro run --pipeline general_data_engineering
   ```
5. **Iterate** if needed by re-running the tool

---

## 📝 Documentation Map

```
              README.md (YOU ARE HERE)
                    ↓
    ┌───────────────┼───────────────┐
    ↓               ↓               ↓
QUICK_START    SETUP_GUIDE   PARAMETER_REF
(2 min)        (10 min)       CARD (5 min)
    ↓               ↓               ↓
Run Now      Learn More      Understand
             FULL_README           Values
             (30 min)
```

---

## 🎯 Choose Your Path

### 🏃 Fast Track (5-10 minutes)
1. Read: QUICK_START.md
2. Run: `python scripts/interactive_parameter_generator.py`
3. Done! ✅

### 📚 Learning Track (30-45 minutes)
1. Read: QUICK_START.md
2. Read: PARAMETER_REFERENCE_CARD.md
3. Read: INTERACTIVE_PARAMETER_GENERATOR_README.md
4. Run: Program with full understanding ✅

### 🔬 Deep Dive (1-2 hours)
1. Read: All documentation
2. Study: Industry examples
3. Review: Source code
4. Run: Custom workflows ✅

---

## 💬 Common Questions

**Q: How long does it take to run?**
A: 5-10 minutes for first time, then you get faster

**Q: Can I change values later?**
A: Yes! Just edit the YAML file or re-run the program

**Q: Do I need all parameters?**
A: Most are optional; defaults work fine

**Q: What if I make a mistake?**
A: Just run again; no data is modified

**Q: Can I automate this?**
A: Yes! See programmatic usage in README

---

## 🏁 Ready to Start?

```bash
python scripts/interactive_parameter_generator.py
```

Or read **[QUICK_START.md](QUICK_START.md)** first (2 minutes)

---

## 📞 Getting Help

1. **Stuck on what a parameter means?**
   → Read: PARAMETER_REFERENCE_CARD.md

2. **Want to understand everything?**
   → Read: INTERACTIVE_PARAMETER_GENERATOR_README.md

3. **Getting an error?**
   → Check troubleshooting sections

4. **Need technical details?**
   → Read: SETUP_GUIDE.md

---

## ✅ You're All Set!

Everything you need is here:
- ✅ Working application
- ✅ Complete documentation
- ✅ Reference materials
- ✅ Example configurations
- ✅ Support resources

**Let's get started!** 🚀

---

**Last Updated**: February 4, 2026
**Status**: Production Ready ✅
**Support**: See documentation files above
