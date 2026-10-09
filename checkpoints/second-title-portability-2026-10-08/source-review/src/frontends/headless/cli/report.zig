//! The analyser's output: the SA-1 candidacy report, the audit and coverage printers, the offload census, the relocation plan, the conversion verdict, the routine tables.
//!
//! Carved out of main.zig as pure code motion; every declaration
//! here is re-exported from main.zig, which stays the root.

const core = @import("snes_core");
const profile = core.profile;
const std = @import("std");
const util = @import("util");
const root_mod = @import("../main.zig");
const testing = std.testing;

const Args = root_mod.Args;
const SaTier = root_mod.SaTier;
const anchorMovie = root_mod.anchorMovie;
const applyStartSave = root_mod.applyStartSave;
const loadStateInto = root_mod.loadStateInto;
const main = root_mod.main;
const report_frames_default = root_mod.report_frames_default;
const run = root_mod.run;
const writeCovOut = root_mod.writeCovOut;
const writeMmioRef = root_mod.writeMmioRef;
/// The success report for an SA-1 conversion attempt, including what the
/// auto-bisect dropped along the way.
pub fn reportSa1(
    io: std.Io,
    gpa: std.mem.Allocator,
    out: *std.Io.Writer,
    args: Args,
    image: []const u8,
    res: core.sa1gen.Result,
    tier: SaTier,
    total: u32,
    sum: profile.Summary,
    conv_sum: profile.Summary,
    dropped: []const u24,
    dropped_why: []const []const u8,
    cov_total: u32,
    cov_late: u32,
) !void {
    const bps = try core.patch.writeBps(gpa, image, res.image);
    const stem = args.rom[0 .. std.mem.lastIndexOfScalar(u8, args.rom, '.') orelse args.rom.len];
    const path = args.gen_out orelse try std.fmt.allocPrint(gpa, "{s}-sa1.bps", .{stem});
    std.Io.Dir.cwd().writeFile(io, .{ .sub_path = path, .data = bps }) catch {
        try out.print("error: cannot write '{s}'\n", .{path});
        try out.flush();
        std.process.exit(1);
    };
    // The invocation, beside its own artifact. A patch whose command has
    // to be remembered is a patch nobody can regenerate.
    const cmd_path = try std.fmt.allocPrint(gpa, "{s}.cmd", .{path});
    const cmd_data = try std.fmt.allocPrint(gpa, "{s}\n", .{args.cmdline});
    std.Io.Dir.cwd().writeFile(io, .{ .sub_path = cmd_path, .data = cmd_data }) catch {};

    try out.print("wrote {s} ({} bytes)\n", .{ path, bps.len });
    try out.print("wrote {s}\n\n", .{cmd_path});
    if (root_mod.mmio_n_g > 0) {
        // The MMIO writer sets beside the patch: stock's and the verified
        // conversion's, plus stock's padding — the reference `--mmio-ref`
        // checks a human take against.
        const mpath = try std.fmt.allocPrint(gpa, "{s}.mmio", .{path});
        writeMmioRef(io, mpath, image, root_mod.mmio_base_g[0..root_mod.mmio_n_g], root_mod.mmio_conv_g[0..root_mod.mmio_n_g]) catch {};
        try out.print("wrote {s} (the MMIO writer sets, for --mmio-ref)\n", .{mpath});
    }
    try writeCovOut(io, gpa, out, args);
    if (args.window) {
        try out.print(
            \\uniform window relocation (v17's architecture):
            \\  boot shim at $00:{x:0>4}; the game KEEPS RUNNING ON THE S-CPU
            \\  its WRAM moved wholesale — low 8 KiB into the S-CPU's BW-RAM window
            \\  ($6000-$7FFF, every relative distance preserved, so indexed bases
            \\  rewrite soundly), $7E/$7F long references re-banked to $40/$41
            \\  {d} long site(s) and {d} absolute site(s) rewritten; {d} D/S/DBR move(s)
            \\  MMIO stays native; the SA-1 never leaves reset — the cart is carried
            \\  for its RAM. This is the enabler for resident offloads over the whole
            \\  working set.
            \\
        , .{
            res.stats.shim_addr,
            res.stats.rewritten_long,
            res.stats.rewritten_abs,
            res.stats.dp_sites,
        });
        if (res.stats.split_sites != 0)
            try out.print(
                "  {} split site(s) dispatch through a thunk instead of a fixed operand:\n  {} on the runtime data bank, {} on the index register's magnitude\n  (tiny-base indexed absolutes — no single operand serves a data base\n  and a ROM walk); {} of them behind a far stub for want of bank room\n",
                .{ res.stats.split_sites, res.stats.split_sites - res.stats.idx_split_sites, res.stats.idx_split_sites, res.stats.split_far },
            );
        if (res.stats.disp_sites != 0)
            try out.print(
                "  {} unmeasured site(s) in full banks share one stub per bank through\n  the cold dispatcher (return-address lookup; ~150 cycles, never-seen code)\n",
                .{res.stats.disp_sites},
            );
        if (res.stats.rewritten_ptr_banks != 0 or res.stats.rewritten_idx_words != 0 or res.stats.rewritten_dma_addrs != 0)
            try out.print(
                "  measured value rewrites: {} pointer-bank byte(s) re-banked, {} dp,X\n  pointer word(s) pre-shifted -$6000, {} dma-addr word(s) pre-shifted\n  +$6000 (addressing state travelling as data — the idioms operand\n  rewrites cannot reach)\n",
                .{ res.stats.rewritten_ptr_banks, res.stats.rewritten_idx_words, res.stats.rewritten_dma_addrs },
            );
        if (res.stats.rewritten_queue_imms != 0)
            try out.print(
                "  {} queue-bank immediate(s) re-banked BY SIGNATURE (LDA #imm16 staged\n  into a dispatch queue's bank column and PLB'd by later code — the\n  XBA/PHA/PLB/PLB consumer names the column; no coverage required)\n",
                .{res.stats.rewritten_queue_imms},
            );
        if (res.stats.rewritten_wmdata_fills != 0)
            try out.print(
                "  {} WMDATA-port fill(s) turned into MVN block moves into BW-RAM BY\n  SIGNATURE (the port writes real WRAM only; the pause map's tilemap\n  loads went to the abandoned home — findings §4o)\n",
                .{res.stats.rewritten_wmdata_fills},
            );
        if (res.stats.rewritten_twin_jsls != 0)
            try out.print(
                "  {} mirror-bank JSL(s) re-banked on their DE-MIRRORED TWIN's\n  evidence — uncovered call sites whose target is already called in\n  its $20-$3F form by covered code (>=2 calls). The class that cost\n  three player-found freezes; no coverage required\n",
                .{res.stats.rewritten_twin_jsls},
            );
        if (res.stats.room_walk_states != 0)
            try out.print(
                "  {} room-state level-data bank(s) re-banked by the ROOM-GRAPH WALK\n  ({} rooms, {} states reached through doors from the landing site —\n  Super Metroid's structure, not coverage: a state no surface loaded\n  kept its stock MB2 bank and decompressed garbage geometry)\n",
                .{ res.stats.rewritten_room_level_banks, res.stats.room_walk_rooms, res.stats.room_walk_states },
            );
        if (res.stats.room_walk_refused_at != 0)
            try out.print("  room-graph walk REFUSED at $8F:{X:0>4} (a header failed validation);\n  level pointers left to evidence alone\n", .{res.stats.room_walk_refused_at});
        if (res.stats.bg_records != 0)
            try out.print(
                "  {} background DMA-list source bank(s) de-mirrored across {} record(s)\n  — the BG2 picture for rooms no surface loaded (else correct foreground\n  over garbage background)\n",
                .{ res.stats.rewritten_bg_banks, res.stats.bg_records },
            );
        if (res.stats.decomp_inline_sites != 0)
            try out.print(
                "  {} decompressor inline-destination bank(s) re-banked BY SIGNATURE\n  ({} `JSL $80:B0FF` sites naming WRAM) — the destination is data in the\n  code stream; a site no recording drove decompressed into real $7E\n  while the game read the stale copy at $40 (wrong tile table = right\n  geometry, wrong textures)\n",
                .{ res.stats.rewritten_decomp_inline_banks, res.stats.decomp_inline_sites },
            );
        if (res.stats.tileset_records != 0)
            try out.print(
                "  {} tileset-table bank(s) de-mirrored ({} records) — the picture\n  (tile table/GFX/palette) for tilesets no surface loaded; without it a\n  reachable room renders tile garbage over a wrong palette\n",
                .{ res.stats.rewritten_tileset_banks, res.stats.tileset_records },
            );
        if (res.stats.tileset_refused_at != 0)
            try out.print("  tileset-table pass REFUSED at $8F:{X:0>4} (a record failed validation)\n", .{res.stats.tileset_refused_at});
        if (res.stats.enemy_headers != 0)
            try out.print(
                "  {} enemy-header bank(s) de-mirrored ({} headers) — the species' AI,\n  palette and instruction-list bank for enemies no surface met; without\n  it a new enemy paints its palette from the wrong megabyte and runs its\n  AI from it\n",
                .{ res.stats.rewritten_enemy_banks, res.stats.enemy_headers },
            );
        if (res.stats.pointer_seed_sites != 0)
            try out.print(
                "  {} pointer-seed immediate(s) translated ({} sites) — long pointers the\n  game seeds from constants (the pause map's tilemap bank and its\n  explored-bits address); without it the map draws from the abandoned\n  WRAM homes\n",
                .{ res.stats.rewritten_pointer_seeds, res.stats.pointer_seed_sites },
            );
        if (res.stats.area_map_entries != 0)
            try out.print(
                "  {} area-map table bank(s) de-mirrored ({} entries) — the per-area map\n  tilemap pointers the HUD minimap and the pause map read through; without\n  it the minimap paints text glyphs for map cells\n",
                .{ res.stats.rewritten_area_map_banks, res.stats.area_map_entries },
            );
        if (res.stats.area_map_refused_at != 0)
            try out.print("  area-map table pass REFUSED at $82:{X:0>4} (an entry failed validation)\n", .{res.stats.area_map_refused_at});
        if (res.stats.rewritten_dasb != 0)
            try out.print(
                "  {} HDMA indirect-bank ($43x7 DASB) write(s) wrapped in a runtime\n  rebank thunk ($7E/$7F->$40/$41 as the write happens — an indirect\n  HDMA whose source is WRAM follows its data into BW-RAM)\n",
                .{res.stats.rewritten_dasb},
            );
        if (res.stats.rewritten_hdma_indirect != 0)
            try out.print(
                "  {} low-WRAM indirect address(es) relocated +$6000 in indirect-HDMA\n  table(s) (a per-scanline HDMA source in the moved low 8 KiB now reads\n  the window copy, not the abandoned mirror)\n",
                .{res.stats.rewritten_hdma_indirect},
            );
        if (res.stats.offload_count != 0) {
            try out.print("  {} routine tree(s) execute ON THE SA-1, verbatim against the shared\n  window (resident by construction, registers+D+DBR through the mailbox):\n", .{res.stats.offload_count});
            for (res.stats.offload_entries[0..res.stats.offload_count], 0..) |e, i| {
                try out.print("    $00:{x:0>4} ({} byte(s) of tree copied{s})\n", .{
                    e,
                    res.stats.offload_copy_len[i],
                    if (res.stats.async_entry == e) @as([]const u8, ", ASYNC — fire-and-forget") else "",
                });
            }
        }
    } else if (args.whole_game) {
        try out.print(
            \\whole-game migration (SA-1 Root):
            \\  boot shim at $00:{x:0>4}, S-CPU service loop at $00:{x:0>4}
            \\  the game executes ENTIRELY on the SA-1 — its WRAM working set lives in
            \\  identity-mapped I-RAM; {d} MMIO site(s) proxied through the I-RAM mailbox
            \\  (NMI masked per transaction), {d} long site(s) re-banked into the window;
            \\  NMI forwarded S-CPU -> SA-1 through CCNT/CNV
            \\
        , .{
            res.stats.shim_addr,     res.stats.park_addr,
            res.stats.offload_sites, res.stats.rewritten_long,
        });
    } else {
        try out.print(
            \\SA-1 conversion (stages S3 + S4):
            \\  shim at $00:{x:0>4}, SA-1 booted at $00:{x:0>4}
            \\  regions moved {d} / blocked {d}; rewrites: {d} long, {d} abs; {d} dp site(s){s}
            \\
        , .{
            res.stats.shim_addr,      res.stats.park_addr,
            res.stats.regions_moved,  res.stats.regions_blocked,
            res.stats.rewritten_long, res.stats.rewritten_abs,
            res.stats.dp_sites,       if (res.stats.d_moved) " (D=$3000)" else "",
        });
        if (res.stats.offload_count != 0) {
            try out.print(
                "  S3b: {} routine(s) execute ON THE SA-1 (first: $00:{x:0>4}; {} call site(s)\n" ++
                    "  re-pointed through message-port stubs, registers marshalled via the I-RAM\n" ++
                    "  mailbox)\n",
                .{ res.stats.offload_count, res.stats.offloaded, res.stats.offload_sites },
            );
            if (res.stats.pointer_offloads != 0) {
                try out.print(
                    "  of those, {} pointer routine(s) (JSL/RTL, runtime-pointer data) run against\n" ++
                        "  an identity-offset BW-RAM shadow of their profiled working set, marshalled\n" ++
                        "  per call; their bodies are COPIES — unseen S-CPU callers see original code\n" ++
                        "  marshal: {} bytes/call both ways, {} sibling entry point(s) folded into the\n" ++
                        "  working set, within the cost budget (marshal < half the measured compute)\n",
                    .{ res.stats.pointer_offloads, res.stats.marshal_bytes, res.stats.marshal_siblings },
                );
                if (res.stats.resident_offloads != 0) try out.print(
                    "  {} of them are BW-RAM RESIDENT: their data is not marshalled at all — the\n" ++
                        "  original body's data bank is rewritten too, so both CPUs address one copy\n" ++
                        "  in BW-RAM (only the direct page is still copied, per call)\n",
                    .{res.stats.resident_offloads},
                );
                if (res.stats.async_entry != 0) try out.print(
                    "  $00:{x:0>4} runs ASYNCHRONOUSLY: its stub fires the SA-1 and returns at\n" ++
                        "  once with the caller's own registers; a fence (at the next call and in\n" ++
                        "  an injected NMI prologue) completes the handshake. Nothing is copied\n" ++
                        "  back — only its BW-RAM-resident effects survive, by contract. The\n" ++
                        "  S-CPU and SA-1 genuinely overlap — this is where the conversion stops\n" ++
                        "  paying for its offloads and starts profiting from them\n",
                    .{res.stats.async_entry},
                );
            }
        } else {
            try out.print("  S3b: no hot routine passed the offload walks; execution stays on the\n  S-CPU (relocation-only patch)\n", .{});
        }
        for (dropped, dropped_why) |d, why| {
            try out.print("  auto-bisect: offload $00:{x:0>4} DROPPED — with it, verification {s}\n", .{ d, why });
        }
    }
    switch (tier) {
        .strict => try out.print(
            "  verified: IDENTICAL — {} frames pixel- and audio-identical (no timing shift)\n",
            .{total},
        ),
        .envelope => try out.print(
            \\  verified: FRAMES IDENTICAL — every one of {} frames pixel-identical; the
            \\  audio stream is phase-shifted (relocated access timing slides the APU
            \\  handshake by a sample) but its per-frame envelope matches: the same sounds
            \\  at the same frames. Sample-exactness is the one thing left UNVERIFIED.
            \\
        , .{total}),
        .equivalent => try out.print(
            \\  verified: EQUIVALENT MODULO TIMING — the same distinct pictures in the same
            \\  order, redistributed across {} frames (a speedup's exact signature); audio
            \\  equivalence is not checkable across a timing shift and goes UNVERIFIED
            \\
        , .{total}),
        .behavioral => try out.print(
            \\  verified: BEHAVIORALLY EQUIVALENT — the game's logic state matches at every
            \\  logic tick over {} frames (compared on the bytes the original actually
            \\  consumes, wherever the conversion relocated them; residual divergence was
            \\  wall-time echoes that self-heal). Pixels, audio, and wall timing change BY
            \\  DESIGN in a slowdown-removing conversion and go UNVERIFIED — eyeball a run.
            \\
        , .{total}),
    }
    try out.print(
        "  measured: dropped frames {} -> {}, mean utilisation {d:.0}% -> {d:.0}%\n",
        .{ sum.lag_frames, conv_sum.lag_frames, sum.mean_util * 100, conv_sum.mean_util * 100 },
    );
    try out.print(
        \\  caveat: code the profile never executed is invisible to the rewriter; a longer
        \\  or more varied capture widens coverage.
        \\
    , .{});
    try printCoverage(out, cov_total, cov_late, total);
    try out.flush();
}

/// Report the capture's coverage and, more usefully, whether it had
/// stopped growing. New instructions still appearing in the last tenth of
/// a run mean the profile had not settled — so whatever the rewriter did,
/// it did on partial evidence.
/// The conversion audit (`--audit`): what the rewriter did with every
/// memory-touching site it saw, and — the part that matters — what it left
/// alone and why.
///
/// The point is a DENOMINATOR. Until this existed, unconverted sites were
/// discovered by playing the game until something broke: twelve of them
/// turned up that way, and the laser bug lived among them for a week. A
/// census does not prove the conversion correct — it cannot, because the
/// hard question is which home an operand addresses at run time and that is
/// not a static property — but it turns "what else is broken?" from a QA
/// lottery into a list with a length.
pub fn printAudit(
    out: *std.Io.Writer,
    image: []const u8,
    ub: []const u8,
    res: *const core.sa1gen.Result,
) !void {
    const V = core.sa1gen.Verdict;
    const a = &res.audit;

    try out.print("\nCONVERSION AUDIT\n", .{});

    // --- reach: how much of the ROM the rewriter can even see ----------
    const dyn = core.usage_map.countOpcodes(ub);
    try out.print(
        "\n  reach: {} instruction(s) executed while profiling",
        .{dyn},
    );
    if (res.stats.cov_static_added != 0)
        try out.print(", + {} found by static\n  descent (--wg-static)", .{res.stats.cov_static_added})
    else
        try out.print("\n  (--wg-static NOT used: code the profile never ran was never rewritten)", .{});
    try out.print("\n", .{});

    // Per bank: instructions seen against bytes that are not blank fill.
    // A bank with content and no coverage is either graphics or code
    // nobody has played into — this cannot tell which, and says so.
    // A bank the descent never entered is a problem only if it holds CODE,
    // and "looks like code" is exactly the judgement a disassembler cannot
    // make on a ROM with no markers. So do not judge it — measure three
    // independent signals and print them side by side:
    //
    //   seen      instructions the rewriter has in hand
    //   calls     JSL/JML sites in seen code naming this bank as a TARGET
    //   data      long accesses and block moves in seen code naming it as
    //             a SOURCE or destination — positive evidence of data
    //   density   how often this bank's bytes are the opcodes that
    //             dominate real 65816 code, against the two banks known to
    //             be code as the yardstick
    //
    // A bank with no coverage, no calls, plenty of data references and a
    // density a third of the code banks' is data, and the report should
    // say so rather than raise an alarm it cannot substantiate.
    const codey = [_]u8{ 0x60, 0x6B, 0x20, 0x22, 0xA9, 0x85, 0xAD, 0x8D };
    try out.print("\n  per bank — ran / seen / calls-in / data-refs / density / non-blank:\n", .{});
    var bank: u32 = 0;
    var suspect: u32 = 0;
    while (bank * 0x8000 < image.len) : (bank += 1) {
        var ran: u32 = 0;
        var a16: u32 = 0x8000;
        while (a16 < 0x10000) : (a16 += 1) {
            const cpu = (bank << 16) | a16;
            if ((ub[cpu] | ub[0x80_0000 | cpu]) & core.usage_map.flag_opcode != 0) ran += 1;
        }
        const seen = res.audit.bank_ops[bank];
        const lo = bank * 0x8000;
        const hi = @min(lo + 0x8000, image.len);
        var content: u32 = 0;
        var hits: u32 = 0;
        for (image[lo..hi]) |b| {
            content += @intFromBool(b != 0xFF and b != 0x00);
            for (codey) |c| hits += @intFromBool(b == c);
        }
        const dens: u32 = if (hi > lo) hits * 1000 / @as(u32, @intCast(hi - lo)) else 0;
        // Code-like, never entered, and nothing references it as data: the
        // only combination this report is willing to call suspicious.
        const odd = seen == 0 and content > 0x1000 and dens >= 80 and
            res.audit.bank_data[bank] == 0;
        if (odd) suspect += 1;
        try out.print("    ${x:0>2}  {d:>5} {d:>5} {d:>5} {d:>6}   .{d:0>3}  {d:>6}{s}\n", .{
            bank,                      ran,  seen,    res.audit.bank_calls[bank],
            res.audit.bank_data[bank], dens, content, if (odd) @as([]const u8, "   <-- code-like, never entered") else "",
        });
    }
    try out.print("  indirect transfers in seen code: {} JMP (abs), {} JMP/JSR (abs,X), {} JMP [abs]\n", .{
        res.audit.n_ind_abs, res.audit.n_ind_absx, res.audit.n_ind_long,
    });
    if (suspect == 0)
        try out.print("  No bank is code-like, unentered AND unreferenced as data.\n", .{})
    else
        try out.print("  {} bank(s) look like code the descent never entered — start there.\n", .{suspect});

    // --- what happened to the sites it did see -------------------------
    const rows = [_]struct { v: V, label: []const u8 }{
        .{ .v = .shifted, .label = "moved into the window (+$6000)" },
        .{ .v = .rebanked, .label = "re-banked $7E/$7F -> $40/$41" },
        .{ .v = .thunk_dbr, .label = "thunked, dispatching on the data bank" },
        .{ .v = .thunk_index, .label = "thunked, dispatching on the index" },
        .{ .v = .left_high, .label = "left: operand >= $2000 (MMIO or ROM)" },
        .{ .v = .left_rom, .label = "left: measured traffic never touched low WRAM" },
        .{ .v = .left_pinned, .label = "left: data bank statically proved BW-RAM" },
        .{ .v = .left_mixed, .label = "LEFT: measured low WRAM, but not only" },
        .{ .v = .left_unproven, .label = "LEFT: no evidence, shape not provable" },
    };
    var total: u32 = 0;
    for (rows) |r| total += a.count(r.v);
    try out.print("\n  {} memory-touching site(s) decided:\n", .{total});
    for (rows) |r| {
        const n = a.count(r.v);
        if (n == 0) continue;
        try out.print("    {d:>6}  {s}\n", .{ n, r.label });
    }

    const hazards = a.count(.left_pinned) + a.count(.left_mixed) + a.count(.left_unproven);
    if (hazards == 0) {
        try out.print("\n  No site was left addressing the abandoned home on a guess.\n", .{});
        return;
    }
    try out.print(
        "\n  {} site(s) still address the pre-conversion home. Each is a bet that\n" ++
            "  the path reaching it does not want low WRAM; `--stale` is the way to\n" ++
            "  collect the ones that lose.\n\n",
        .{hazards},
    );
    for (a.sites[0..a.n_sites]) |s| {
        const b: u32 = s.file / 0x8000;
        const a16: u32 = 0x8000 + (s.file % 0x8000);
        var ev: [4]u8 = "----".*;
        if (s.ev & core.usage_map.site_wram_low != 0) ev[0] = 'L';
        if (s.ev & core.usage_map.site_rom != 0) ev[1] = 'R';
        if (s.ev & core.usage_map.site_wram_bank != 0) ev[2] = 'B';
        if (s.ev & core.usage_map.site_other != 0) ev[3] = 'O';
        try out.print("    ${x:0>2}:{x:0>4}  op ${x:0>2}  ${x:0>4}  ev {s}  {s}\n", .{
            b, a16, s.op, s.v, &ev, @tagName(s.verdict),
        });
    }
    if (a.truncated != 0)
        try out.print("    ... and {} more (list capped)\n", .{a.truncated});
}

pub fn printCoverage(out: *std.Io.Writer, total_ops: u32, late_ops: u32, frames: u32) !void {
    const late_pct = @as(f64, @floatFromInt(late_ops)) * 100 /
        @as(f64, @floatFromInt(@max(1, total_ops)));
    try out.print("  coverage: {} instruction(s) seen executing; {} of them ({d:.1}%) first\n" ++
        "  appeared in the last tenth of {} frames", .{ total_ops, late_ops, late_pct, frames });
    // A handful of stragglers is normal — a rare branch, a one-off path.
    // The signal worth acting on is a capture that was still finding code
    // at a real rate when it ended, because then whatever the rewriter
    // did, it did on evidence that had not settled.
    if (late_pct >= coverage_unsettled_pct) {
        try out.print(" — the profile had NOT settled, so\n" ++
            "  this rests on partial evidence. Extend --frames, or drive a real playthrough\n" ++
            "  with --movie.\n", .{});
    } else {
        try out.print(": effectively settled.\n", .{});
    }
}

/// Late-discovery share above which a capture counts as unsettled. Below
/// it, the stragglers are rare branches rather than unexplored game.
pub const coverage_unsettled_pct: f64 = 1.0;

/// `--sa1-report`: run the game with the frame-budget profiler and report
/// whether it is CPU-bound.
///
/// Without `--movie` nothing presses any buttons, so what gets profiled is
/// whatever the game does on its own — the attract/demo loop for most carts, a
/// title screen for the rest. That is a real limitation and the report says so,
/// because a title screen idling at 8% utilisation is not evidence of anything.
/// A recorded playthrough is the way out: it replays real input from power-on
/// and verifies it stayed in sync, so the profile describes gameplay.
/// The SA-1 game-loop offload census (profile.Census): how much of the
/// frame the main loop's own work is — the share an offload can take off
/// the S-CPU — against the interrupt handlers' share, and every hardware
/// register the main loop touches, which is what the S-CPU would have to
/// keep doing on the SA-1's behalf.
pub fn printOffloadCensus(out: *std.Io.Writer, samples: []const profile.FrameSample, census: *const profile.Census, prof: *const profile.Profiler) !void {
    if (samples.len == 0) return;
    var int_sum: f64 = 0;
    var main_sum: f64 = 0;
    var idle_sum: f64 = 0;
    var main_max: f64 = 0;
    var int_max: f64 = 0;
    var over_alone: usize = 0; // frames the main loop's work alone would overrun
    var over_lag: usize = 0; // lag frames where the main loop, not the handler, is the bulk
    var lag_frames: usize = 0;
    var budget: f64 = 0;
    for (samples) |smp| {
        const tot: f64 = @floatFromInt(smp.work + smp.idle);
        if (tot == 0) continue;
        if (budget == 0 or tot < budget) budget = tot; // one frame's cycles (a lag frame spans more)
        const iw: f64 = @floatFromInt(smp.int_work);
        const mw: f64 = @floatFromInt(smp.main_work);
        int_sum += iw / tot;
        main_sum += mw / tot;
        idle_sum += @as(f64, @floatFromInt(smp.idle)) / tot;
        if (mw / tot > main_max) main_max = mw / tot;
        if (iw / tot > int_max) int_max = iw / tot;
        if (smp.lag) {
            lag_frames += 1;
            if (mw > iw) over_lag += 1;
        }
    }
    for (samples) |smp| if (budget != 0 and @as(f64, @floatFromInt(smp.main_work)) > budget * 0.9) {
        over_alone += 1;
    };
    const n: f64 = @floatFromInt(samples.len);
    try out.print("\n  SA-1 offload census (main loop vs interrupt handlers)\n", .{});
    try out.print("    frame time        main-loop work {d:.0}% (max {d:.0}%)   NMI/IRQ work {d:.0}% (max {d:.0}%)   idle {d:.0}%\n", .{
        main_sum / n * 100, main_max * 100, int_sum / n * 100, int_max * 100, idle_sum / n * 100,
    });
    try out.print("    lag frames        {} — in {} of them the main loop, not the handler, is the larger share\n", .{ lag_frames, over_lag });
    try out.print("    main loop > 90% of a frame by itself: {} frame(s)\n", .{over_alone});
    // Register census, per context.
    const names = [_][]const u8{ "main loop", "interrupt handlers" };
    for (0..2) |c| {
        var total: u64 = 0;
        var by_class: [7]u64 = @splat(0);
        var distinct: usize = 0;
        for (census.count[c], 0..) |cnt, b| {
            if (cnt == 0) continue;
            total += cnt;
            distinct += 1;
            by_class[@intFromEnum(profile.Census.classOf(profile.Census.regOf(b)))] += cnt;
        }
        try out.print("    {s}: {d:.1} register touches per frame over {} distinct register(s) — ppu {d:.1}  apu {d:.1}  wram-port {d:.1}  dma {d:.1}  cpu {d:.1}  joypad {d:.1}  mul/div {d:.1}\n", .{
            names[c],
            @as(f64, @floatFromInt(total)) / n,
            distinct,
            @as(f64, @floatFromInt(by_class[0])) / n,
            @as(f64, @floatFromInt(by_class[1])) / n,
            @as(f64, @floatFromInt(by_class[2])) / n,
            @as(f64, @floatFromInt(by_class[3])) / n,
            @as(f64, @floatFromInt(by_class[4])) / n,
            @as(f64, @floatFromInt(by_class[5])) / n,
            @as(f64, @floatFromInt(by_class[6])) / n,
        });
        // The heaviest registers, with the sites that touch them.
        var shown: usize = 0;
        var used: [profile.Census.buckets]bool = @splat(false);
        while (shown < 20) : (shown += 1) {
            var best: ?usize = null;
            for (census.count[c], 0..) |cnt, b| {
                if (cnt == 0 or used[b]) continue;
                if (best == null or cnt > census.count[c][best.?]) best = b;
            }
            const b = best orelse break;
            used[b] = true;
            const reg = profile.Census.regOf(b);
            try out.print("      ${X:0>4} {s:<9} {d:>9.2}/frame  from", .{ reg, @tagName(profile.Census.classOf(reg)), @as(f64, @floatFromInt(census.count[c][b])) / n });
            for (census.pcs[c][b][0..census.n_pcs[c][b]]) |q| try out.print(" ${X:0>2}:{X:0>4}", .{ q >> 16, q & 0xFFFF });
            if (census.n_pcs[c][b] == profile.Census.pcs_cap) try out.print(" ...", .{});
            try out.print("\n", .{});
        }
    }

    // --- what the mainloop split would need, from the census -----------
    // IO routines: every main-loop routine that touches the APU, the
    // PPU, the WRAM port or the DMA unit. Deferred (`:d`) when any of
    // its touches are READS — a handshake spins forever on the SA-1's
    // open bus; RTL-shaped (`:l`) when it was JSL-called. Mirror ranges:
    // the main-loop sites reading $4212 or the joypad, a window each.
    var ents: [64]u24 = undefined;
    var ent_read: [64]bool = undefined;
    var n_ents: usize = 0;
    for (census.count[0], 0..) |cnt, b| {
        if (cnt == 0) continue;
        const cls = profile.Census.classOf(profile.Census.regOf(b));
        if (cls == .math or cls == .cpu or cls == .joypad) continue;
        const is_read = census.writes[0][b] < cnt;
        for (census.entries[0][b][0..census.n_pcs[0][b]]) |e| {
            if (e == 0) continue;
            var k: usize = 0;
            while (k < n_ents and ents[k] != e) : (k += 1) {}
            if (k == n_ents) {
                if (n_ents == ents.len) break;
                ents[n_ents] = e;
                ent_read[n_ents] = false;
                n_ents += 1;
            }
            if (is_read) ent_read[k] = true;
        }
    }
    if (n_ents != 0) {
        try out.print("    split IO routines (main-loop routines touching hardware; :d = has reads, :l = JSL-called):\n", .{});
        for (ents[0..n_ents], 0..) |e, k| {
            const rtl = if (prof.routineInfo(e)) |r| r.mostlyLongReturn() else false;
            // Deferred when the routine READS hardware (a handshake) or WRITES
            // WRAM (a body run on both CPUs would advance that state twice).
            const wram_w = if (prof.routineInfo(e)) |r| r.writes_wram else false;
            try out.print("      --wg-split-io {X:0>6}{s}{s}", .{ e, if (ent_read[k] or wram_w) ":d" else "", if (rtl) ":l" else "" });
            if (prof.routineInfo(e)) |r| {
                try out.print("   ({} calls, regs", .{r.calls});
                for (r.mmio_regs[0..r.n_mmio_regs]) |reg| try out.print(" ${X:0>4}", .{reg});
                try out.print(")", .{});
            }
            try out.print("\n", .{});
        }
    }
    var n_vbl: usize = 0;
    var vbl_seen: [32]u24 = undefined;
    for (census.count[0], 0..) |cnt, b| {
        if (cnt == 0) continue;
        const reg = profile.Census.regOf(b);
        if (reg != 0x4212 and !(reg >= 0x4218 and reg <= 0x421F)) continue;
        for (census.pcs[0][b][0..census.n_pcs[0][b]]) |pc| {
            const win: u24 = pc & 0xFFFFC0;
            var dup = false;
            for (vbl_seen[0..n_vbl]) |v| if (v == win) {
                dup = true;
            };
            if (dup or n_vbl == vbl_seen.len) continue;
            vbl_seen[n_vbl] = win;
            n_vbl += 1;
            if (n_vbl == 1) try out.print("    split mirror ranges (main-loop $4212 / joypad readers, a 64-byte window each — widen to the routine):\n", .{});
            try out.print("      --wg-split-vbl {X:0>6}-{X:0>6}\n", .{ win, win + 0x40 });
        }
    }
}

/// Identity of the audited upstream base, not a claim that this evidence
/// collector is identical to the upstream checkout.
const evidence_source_base_sha = "be4edb712f5c7c0f9c9a8688085f1dd39f6f4843";
const evidence_schema_version: u32 = 1;
const evidence_phase1_base_sha = "e0ea80284cd8cfa971c0b00f7ef525d99fad69dc";
const evidence_phase2a_base_sha = "7e9f076e33510bf09a8358504f52fa2d23bc7e24";
const work_probe_recipe_max_bytes: usize = 16 * 1024;
const candidate_recipe_max_bytes: usize = 16 * 1024;

const CaptureMetadata = struct {
    initial_frame: u64,
    initial_master_clock: u64,
    initial_scanline: u32,
    initial_state_sha256: [64]u8,
    pre_intervention_state_sha256: ?[64]u8 = null,
    initial_cpu_divisor: u8 = 1,
    sample_limit: u32,
    frames_run: u64,
    movie_entries_consumed: usize,
    movie_input_complete: bool,
    movie_tail_complete: bool,
};

const CycleBuckets = struct {
    cpu_master_cycles: u64 = 0,
    gdma_master_cycles: u64 = 0,
    hdma_master_cycles: u64 = 0,
    elapsed_master_cycles: u64 = 0,
    /// Subsets of CPU time; never add these to the exclusive buckets.
    halted_master_cycles: u64 = 0,
    stopped_master_cycles: u64 = 0,
};

const HeuristicAnnotations = struct {
    work_master_cycles: u64,
    idle_master_cycles: u64,
    interrupt_work_master_cycles: u64,
    main_work_master_cycles: u64,
};

const EvidenceFrame = struct {
    sample_index: usize,
    emulated_frame_index: u64,
    interval_start_master_clock: u64,
    interval_end_master_clock: u64,
    initial_partial: bool,
    input_poll_reads: u64,
    input_poll_observed: bool,
    measured: CycleBuckets,
    accounting_residual_master_cycles: i128,
    accounting_matches: bool,
    accounting_errors: u32,
    heuristic_annotations: HeuristicAnnotations,
};

const PollEvidence = enum {
    no_samples,
    no_input_poll_signal,
    input_poll_gaps_observed,
    input_poll_every_sampled_interval,
};

fn classifyPollEvidence(samples: []const profile.FrameSample) PollEvidence {
    if (samples.len == 0) return .no_samples;
    var polled: usize = 0;
    for (samples) |s| if (s.input_poll_reads != 0) {
        polled += 1;
    };
    if (polled == 0) return .no_input_poll_signal;
    if (polled != samples.len) return .input_poll_gaps_observed;
    return .input_poll_every_sampled_interval;
}

fn sha256Hex(bytes: []const u8) [64]u8 {
    var digest: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(bytes, &digest, .{});
    return digestHex(digest);
}

fn digestHex(digest: [32]u8) [64]u8 {
    const digits = "0123456789abcdef";
    var hex: [64]u8 = undefined;
    for (digest, 0..) |b, i| {
        hex[i * 2] = digits[b >> 4];
        hex[i * 2 + 1] = digits[b & 15];
    }
    return hex;
}

const LoadedWorkProbe = struct {
    recipe: core.work_probe.Recipe,
    recipe_sha256: [64]u8,
    loaded_rom_sha256: [64]u8,
};

const LoadedCandidateWindow = struct {
    config: core.candidate_timing.Config,
    recipe_sha256: [64]u8,
    loaded_rom_sha256: [64]u8,
};

fn candidateString(object: std.json.ObjectMap, field: []const u8) ![]const u8 {
    const value = object.get(field) orelse return error.MissingCandidateWindowField;
    return switch (value) {
        .string => |str| str,
        else => error.InvalidCandidateWindowFieldType,
    };
}

fn candidatePc(object: std.json.ObjectMap, field: []const u8) !u24 {
    return probeHex(u24, try candidateString(object, field)) catch return error.InvalidCandidateWindowPc;
}

/// Closed schema, bound to the exact loaded image and exact recipe bytes.
/// The divisor belongs to the guarded CLI mode, never to untrusted JSON.
fn parseCandidateWindowRecipe(gpa: std.mem.Allocator, bytes: []const u8, loaded_rom_sha256: [64]u8, divisor: u8) !LoadedCandidateWindow {
    if (bytes.len > candidate_recipe_max_bytes) return error.CandidateWindowRecipeTooLarge;
    if (divisor != 1 and divisor != 2) return error.ExperimentalAnchoredCpuSpeed;
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{
        .duplicate_field_behavior = .@"error",
        .max_value_len = candidate_recipe_max_bytes,
    });
    defer parsed.deinit();
    const object = switch (parsed.value) {
        .object => |obj| obj,
        else => return error.CandidateWindowRecipeMustBeObject,
    };
    const fields = [_][]const u8{ "schema_version", "caller_pc", "entry_pc", "return_pc", "loaded_rom_sha256" };
    for (object.keys()) |key| {
        var known = false;
        for (fields) |field| if (std.mem.eql(u8, key, field)) {
            known = true;
            break;
        };
        if (!known) return error.UnknownCandidateWindowField;
    }
    const schema = object.get("schema_version") orelse return error.MissingCandidateWindowField;
    switch (schema) {
        .integer => |n| if (n != 1) return error.UnsupportedCandidateWindowSchema,
        else => return error.InvalidCandidateWindowFieldType,
    }
    var expected_sha256: [64]u8 = undefined;
    const expected = try candidateString(object, "loaded_rom_sha256");
    if (expected.len != expected_sha256.len) return error.InvalidCandidateWindowRomHash;
    for (expected, 0..) |digit, i| {
        if (!std.ascii.isHex(digit)) return error.InvalidCandidateWindowRomHash;
        expected_sha256[i] = std.ascii.toLower(digit);
    }
    if (!std.mem.eql(u8, &expected_sha256, &loaded_rom_sha256)) return error.CandidateWindowRomMismatch;
    const config: core.candidate_timing.Config = .{
        .caller_pc = try candidatePc(object, "caller_pc"),
        .entry_pc = try candidatePc(object, "entry_pc"),
        .return_pc = try candidatePc(object, "return_pc"),
        .divisor = divisor,
    };
    // A native JSL returns to the next instruction in the same bank. Reject
    // wraparound and ambiguous marker roles before attaching a controller.
    if (@as(u16, @truncate(config.caller_pc)) > 0xfffb or
        @as(u32, config.return_pc) != @as(u32, config.caller_pc) + 4)
        return error.CandidateWindowReturnPc;
    if (config.entry_pc == config.caller_pc or config.entry_pc == config.return_pc)
        return error.CandidateWindowAmbiguousPc;
    return .{ .config = config, .recipe_sha256 = sha256Hex(bytes), .loaded_rom_sha256 = expected_sha256 };
}

fn probeString(object: std.json.ObjectMap, field: []const u8) ![]const u8 {
    const value = object.get(field) orelse return error.MissingWorkProbeField;
    return switch (value) {
        .string => |str| str,
        else => error.InvalidWorkProbeFieldType,
    };
}

fn probeInteger(object: std.json.ObjectMap, field: []const u8, min: i64, max: i64) !u16 {
    const value = object.get(field) orelse return error.MissingWorkProbeField;
    const n = switch (value) {
        .integer => |integer| integer,
        else => return error.InvalidWorkProbeFieldType,
    };
    if (n < min or n > max) return error.WorkProbeIntegerOutOfRange;
    return @intCast(n);
}

fn probeOptionalBoolean(object: std.json.ObjectMap, field: []const u8) !bool {
    const value = object.get(field) orelse return false;
    return switch (value) {
        .bool => |boolean| boolean,
        else => error.InvalidWorkProbeFieldType,
    };
}

fn probeHex(comptime T: type, text: []const u8) !T {
    const digits = if (std.mem.startsWith(u8, text, "0x") or std.mem.startsWith(u8, text, "0X")) text[2..] else text;
    if (digits.len == 0 or digits.len > @divTrunc(@bitSizeOf(T) + 3, 4))
        return error.InvalidWorkProbeHex;
    for (digits) |digit| if (!std.ascii.isHex(digit)) return error.InvalidWorkProbeHex;
    return std.fmt.parseInt(T, digits, 16) catch return error.InvalidWorkProbeHex;
}

/// JSON is deliberately a closed schema. In particular, no scene label,
/// semantic-validation flag or user-provided causal verdict can be accepted.
/// The digest binds the exact bounded recipe bytes, including whitespace.
fn parseWorkProbeRecipe(gpa: std.mem.Allocator, bytes: []const u8, loaded_rom_sha256: [64]u8) !LoadedWorkProbe {
    if (bytes.len > work_probe_recipe_max_bytes) return error.WorkProbeRecipeTooLarge;
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{
        .duplicate_field_behavior = .@"error",
        .max_value_len = work_probe_recipe_max_bytes,
    });
    defer parsed.deinit();
    const object = switch (parsed.value) {
        .object => |obj| obj,
        else => return error.WorkProbeRecipeMustBeObject,
    };
    const fields = [_][]const u8{
        "schema_version", "start_pc", "end_pc",            "result_wram_offset",
        "result_bytes",   "max_jobs", "loaded_rom_sha256", "sequence_u16_offset",
        "allow_initial_unmatched_end",
    };
    for (object.keys()) |key| {
        var known = false;
        for (fields) |field| if (std.mem.eql(u8, key, field)) {
            known = true;
            break;
        };
        if (!known) return error.UnknownWorkProbeField;
    }
    if (try probeInteger(object, "schema_version", 1, 1) != 1) unreachable;
    var expected_sha256: [64]u8 = undefined;
    const expected = try probeString(object, "loaded_rom_sha256");
    if (expected.len != expected_sha256.len) return error.InvalidWorkProbeRomHash;
    for (expected, 0..) |digit, i| {
        if (!std.ascii.isHex(digit)) return error.InvalidWorkProbeRomHash;
        expected_sha256[i] = std.ascii.toLower(digit);
    }
    if (!std.mem.eql(u8, &expected_sha256, &loaded_rom_sha256)) return error.WorkProbeRomMismatch;
    const result_bytes = try probeInteger(object, "result_bytes", 1, 256);
    const recipe: core.work_probe.Recipe = .{
        .start_pc = try probeHex(u24, try probeString(object, "start_pc")),
        .end_pc = try probeHex(u24, try probeString(object, "end_pc")),
        .result_offset = try probeHex(u32, try probeString(object, "result_wram_offset")),
        .result_bytes = result_bytes,
        .max_jobs = try probeInteger(object, "max_jobs", 1, 128),
        .sequence_u16_offset = if (object.contains("sequence_u16_offset"))
            try probeInteger(object, "sequence_u16_offset", 0, @as(i64, result_bytes) - 2)
        else
            null,
        .allow_initial_unmatched_end = try probeOptionalBoolean(object, "allow_initial_unmatched_end"),
    };
    try recipe.validate();
    return .{
        .recipe = recipe,
        .recipe_sha256 = sha256Hex(bytes),
        .loaded_rom_sha256 = expected_sha256,
    };
}

const WorkProbeDeltas = struct {
    elapsed_master_cycles: i128,
    cpu_master_cycles: i128,
    gdma_master_cycles: i128,
    hdma_master_cycles: i128,
    accounting_residual_master_cycles: i128,
    accounting_matches: bool,
};

fn probeDeltas(job: core.work_probe.Job) ?WorkProbeDeltas {
    const end = job.end orelse return null;
    const elapsed = @as(i128, end.master_clock) - job.start.master_clock;
    const cpu = @as(i128, end.cpu_master_cycles) - job.start.cpu_master_cycles;
    const gdma = @as(i128, end.gdma_master_cycles) - job.start.gdma_master_cycles;
    const hdma = @as(i128, end.hdma_master_cycles) - job.start.hdma_master_cycles;
    const residual = elapsed - cpu - gdma - hdma;
    return .{
        .elapsed_master_cycles = elapsed,
        .cpu_master_cycles = cpu,
        .gdma_master_cycles = gdma,
        .hdma_master_cycles = hdma,
        .accounting_residual_master_cycles = residual,
        .accounting_matches = elapsed >= 0 and cpu >= 0 and gdma >= 0 and hdma >= 0 and residual == 0,
    };
}

const ProbeDeadlineObservation = enum {
    invalid_observer_evidence,
    incomplete_job,
    deadline_boundary_not_observed,
    completed_at_or_before_configured_deadline,
    completed_after_configured_deadline,
};

fn probeDeadlineObservation(job: core.work_probe.Job, invalid: bool) ProbeDeadlineObservation {
    if (invalid) return .invalid_observer_evidence;
    const end = job.end orelse return .incomplete_job;
    const deadline = job.deadline orelse return .deadline_boundary_not_observed;
    return if (end.master_clock <= deadline.scheduled_master_clock)
        .completed_at_or_before_configured_deadline
    else
        .completed_after_configured_deadline;
}

/// Add optional observations without changing the legacy JSON object shape.
fn writeExtendedJson(jws: anytype, base: anytype, extra: anytype) !void {
    try jws.beginObject();
    inline for (std.meta.fields(@TypeOf(base))) |field| {
        try jws.objectField(field.name);
        try jws.write(@field(base, field.name));
    }
    inline for (std.meta.fields(@TypeOf(extra))) |field| {
        try jws.objectField(field.name);
        try jws.write(@field(extra, field.name));
    }
    try jws.endObject();
}

const InitialStateEvidence = struct {
    source: []const u8,
    capture: CaptureMetadata,
    explicit_state_requested: bool,
    explicit_srm_requested: bool,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const base = .{
            .source = self.source,
            .serialized_machine_sha256 = @as([]const u8, &self.capture.initial_state_sha256),
            .hash_scope = "effective machine after state, save and movie anchor loading, before input feed",
            .explicit_state_requested = self.explicit_state_requested,
            .explicit_srm_requested = self.explicit_srm_requested,
            .emulated_frame_index = self.capture.initial_frame,
            .master_clock = self.capture.initial_master_clock,
            .scanline = self.capture.initial_scanline,
        };
        if (self.capture.pre_intervention_state_sha256) |*hash| {
            try writeExtendedJson(jws, base, .{ .pre_intervention_serialized_machine_sha256 = @as([]const u8, hash) });
        } else try jws.write(base);
    }
};

const CpuTimingEvidence = struct {
    args: Args,
    capture: CaptureMetadata,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const args = self.args;
        const capture = self.capture;
        const window = args.experimental_candidate_window != null;
        const speed: ?u8 = if (args.experimental_anchored_cpu_speed != null) args.experimental_anchored_cpu_speed else args.experimental_cpu_speed;
        const pre_sha: ?[]const u8 = if (capture.pre_intervention_state_sha256) |*hash| hash else null;
        const base = .{
            .requested = speed != null,
            .speed_multiplier = speed,
            .actual_speed_multiplier = if (speed != null) @as(?u8, capture.initial_cpu_divisor) else null,
            .phase = if (args.experimental_anchored_cpu_speed != null) @as(?[]const u8, "after_verified_movie_anchor") else if (args.experimental_cpu_speed != null) @as(?[]const u8, "power_on") else null,
            .expected_pre_intervention_state_sha256 = args.experimental_anchor_state_sha256,
            .pre_intervention_state_sha256 = pre_sha,
            .effective_state_sha256 = if (speed != null) @as(?[]const u8, &capture.initial_state_sha256) else null,
            .constant_movie_inputs_required = args.experimental_anchored_cpu_speed != null,
            .source_base_sha = evidence_phase2a_base_sha,
            .model = if (window) @as([]const u8, "modeled candidate-window S-CPU-owned instruction/internal+bus timing intervention") else "modeled S-CPU-owned instruction/internal+bus timing intervention",
            .cpu_memory_access_waits_scaled = speed == 2,
            .gdma_hdma_bus_access_timing_scaled = false,
            .gdma_hdma_fixed_costs_scaled = false,
            .nominal_ppu_apu_scheduler_timing_scaled = false,
            .cartridge_chip_timing_scaled = false,
            .applied_at = if (window) @as(?[]const u8, "controller attached after verified movie anchor; divisor selected only after a validated native JSL root entry and before its next CPU step") else if (args.experimental_anchored_cpu_speed != null) @as(?[]const u8, "after movie-anchor load, identity/baseline/clock checks and expected effective-state SHA verification; before input feed and capture") else if (args.experimental_cpu_speed != null) @as(?[]const u8, "after power-on console initialization, before initial-state hash and capture") else null,
            .initial_divisor_remainder = if (speed != null) @as(?u32, 0) else null,
            .scope = if (window) @as([]const u8, "Only validated candidate-window CPU steps and their memory-access waits scale. Nested interrupts entered after candidate-call arming, outside CPU steps, DMA/HDMA and nominal peripherals stay at baseline timing. A witnessed candidate root inside an already-running outer interrupt remains eligible. This is neither hardware overclock nor an SA-1 proxy.") else "CPU-owned memory-access waits also scale; this is neither hardware overclock nor an SA-1 proxy. External events may be observed at different instruction boundaries.",
            .apu_dma_restriction = "Experimental captures reject DMA/HDMA accesses to APU ports; inherited APU clock rewind behavior is outside this model's verified scope.",
            .interpretation = "A single report cannot establish a CPU timing response; probe and configured deadline semantics remain unvalidated.",
        };
        if (window) {
            try writeExtendedJson(jws, base, .{
                .requested_mode = "candidate_window",
                .requested_inside_divisor = speed,
                .outside_divisor = @as(u8, 1),
                .initial_bus_divisor = capture.initial_cpu_divisor,
                .actual_speed_multiplier_scope = "initial baseline Bus divisor; per-step candidate selection is recorded in candidate_timing_experiment",
            });
        } else try jws.write(base);
    }
};

const CandidateTimingEvidence = struct {
    loaded: *const LoadedCandidateWindow,
    controller: *const core.candidate_timing.Controller,
    end_divisor_remainder: u32,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const controller = self.controller;
        try jws.write(.{
            .schema_version = @as(u32, 1),
            .config = .{
                .schema_version = @as(u32, 1),
                .caller_pc = self.loaded.config.caller_pc,
                .entry_pc = self.loaded.config.entry_pc,
                .return_pc = self.loaded.config.return_pc,
                .loaded_rom_sha256 = @as([]const u8, &self.loaded.loaded_rom_sha256),
            },
            .input_recipe_sha256 = @as([]const u8, &self.loaded.recipe_sha256),
            .controller_config = controller.config,
            .requested_inside_divisor = self.loaded.config.divisor,
            .outside_divisor = @as(u8, 1),
            .initial_divisor_remainder = @as(u32, 0),
            .end_divisor_remainder = self.end_divisor_remainder,
            .failure = controller.failure,
            .counters = controller.counters,
            .unobserved_prefix = controller.unobserved_prefix,
            .record_count = controller.record_count,
            .records = controller.records[0..controller.record_count],
            .capture_scope = "Whole bounded run including skipped frames; controller context, counters and remainder persist across the profiling epoch reset.",
            .window_semantics = "A validated native JSL at caller_pc arms a root; entry_pc begins the candidate window; only a validated root RTL returning to return_pc closes it. Nested calls stay inside. Initial unobserved execution and unclosed final windows have no inferred completion.",
            .interrupts = "Nested interrupts entered after candidate-call arming remain 1x, including dispatch, handlers, their callees and RTI. A candidate root inside an already-running outer NMI/IRQ remains eligible; pre-anchor outer context is not reconstructed.",
            .fixed_peripherals = "DMA/HDMA bus accesses and fixed costs, nominal PPU/APU scheduler timing and cartridge chip timing are not scaled.",
            .remainder_semantics = "The CPU divisor remainder is carried across transitions and profiling epochs; it is not reset on window entry, interrupt or return.",
            .interpretation = "Experimental local CPU timing counterfactual, not an SA-1 model, relocation result or proof of a causal bottleneck.",
        });
    }
};

fn CandidateReportEvidence(comptime Base: type) type {
    return struct {
        base: Base,
        candidate: CandidateTimingEvidence,

        pub fn jsonStringify(self: @This(), jws: anytype) !void {
            try writeExtendedJson(jws, self.base, .{ .candidate_timing_experiment = self.candidate });
        }
    };
}

const WorkProbeConfigEvidence = struct {
    config: *const LoadedWorkProbe,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const recipe = self.config.recipe;
        const base = .{
            .schema_version = @as(u32, 1),
            .start_pc = recipe.start_pc,
            .end_pc = recipe.end_pc,
            .result_wram_offset = recipe.result_offset,
            .result_bytes = recipe.result_bytes,
            .max_jobs = recipe.max_jobs,
            .loaded_rom_sha256 = @as([]const u8, &self.config.loaded_rom_sha256),
        };
        if (recipe.sequence_u16_offset) |offset| {
            if (recipe.allow_initial_unmatched_end) {
                try writeExtendedJson(jws, base, .{ .sequence_u16_offset = offset, .allow_initial_unmatched_end = true });
            } else try writeExtendedJson(jws, base, .{ .sequence_u16_offset = offset });
        } else if (recipe.allow_initial_unmatched_end) {
            try writeExtendedJson(jws, base, .{ .allow_initial_unmatched_end = true });
        } else try jws.write(base);
    }
};

const WorkProbeExcludedPrefixEvidence = struct {
    prefix: core.work_probe.ExcludedInitialPrefix,
    sequence_configured: bool,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const base = .{ .end = self.prefix.end };
        if (self.sequence_configured) {
            try writeExtendedJson(jws, base, .{ .sequence_at_end = self.prefix.sequence_at_end });
        } else try jws.write(base);
    }
};

const WorkProbeJobEvidence = struct {
    job: core.work_probe.Job,
    invalid: bool,
    sequence_configured: bool = false,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        var result_hex: [64]u8 = undefined;
        if (self.job.result_sha256) |digest| result_hex = digestHex(digest);
        const margin: ?i128 = if (self.job.end != null and self.job.deadline != null)
            @as(i128, self.job.deadline.?.scheduled_master_clock) - self.job.end.?.master_clock
        else
            null;
        const base = .{
            .index = self.job.index,
            .start = self.job.start,
            .end = self.job.end,
            .result_sha256 = if (self.job.result_sha256 != null) @as(?[]const u8, &result_hex) else null,
            .configured_next_vblank_deadline = self.job.deadline,
            .measured_deltas = probeDeltas(self.job),
            .completion_vs_configured_deadline = probeDeadlineObservation(self.job, self.invalid),
            .configured_deadline_margin_master_cycles = margin,
        };
        if (self.sequence_configured) {
            try writeExtendedJson(jws, base, .{
                .sequence_at_start = self.job.sequence_at_start,
                .sequence_at_end = self.job.sequence_at_end,
            });
        } else try jws.write(base);
    }
};

const WorkProbeSummary = struct {
    evidence_status: []const u8,
    completed_jobs: usize = 0,
    incomplete_jobs: usize = 0,
    jobs_without_observed_deadline: usize = 0,
    complete_job_and_deadline_observations: usize = 0,
};

fn summariseWorkProbe(observer: *const core.work_probe.Observer) WorkProbeSummary {
    var summary: WorkProbeSummary = .{ .evidence_status = undefined };
    for (observer.records[0..observer.count]) |job| {
        if (job.end != null) summary.completed_jobs += 1 else summary.incomplete_jobs += 1;
        if (job.deadline == null) summary.jobs_without_observed_deadline += 1;
        if (job.end != null and job.deadline != null) summary.complete_job_and_deadline_observations += 1;
    }
    summary.evidence_status = if (observer.failure != null)
        "invalid"
    else if (!observer.enabled)
        "epoch_not_started"
    else if (observer.count == 0)
        "no_jobs_observed"
    else if (summary.incomplete_jobs != 0)
        "incomplete_jobs"
    else if (summary.jobs_without_observed_deadline != 0)
        "deadline_boundaries_unobserved"
    else
        "complete_observations_semantics_unvalidated";
    return summary;
}

const WorkProbeEvidence = struct {
    config: *const LoadedWorkProbe,
    observer: *const core.work_probe.Observer,

    pub fn jsonStringify(self: @This(), jws: anytype) !void {
        const observer = self.observer;
        const summary = summariseWorkProbe(observer);
        var jobs: [128]WorkProbeJobEvidence = undefined;
        for (observer.records[0..observer.count], jobs[0..observer.count]) |job, *record| {
            record.* = .{ .job = job, .invalid = observer.failure != null, .sequence_configured = self.config.recipe.sequence_u16_offset != null };
        }
        const base = .{
            .schema_version = @as(u32, 1),
            .recipe_sha256 = @as([]const u8, &self.config.recipe_sha256),
            .recipe_sha256_scope = "exact recipe file bytes",
            .effective_config = WorkProbeConfigEvidence{ .config = self.config },
            .config_address_encoding = "integer CPU bus PCs and physical WRAM byte offset; input addresses are hexadecimal strings",
            .rom_identity_matches = true,
            .rom_identity_scope = "loaded post-patch image after copier-header stripping and power-of-two mirror padding",
            .probe_semantics = "unvalidated",
            .configured_deadline_semantics = "unvalidated",
            .configured_deadline = "next observed VBlank after start; compare completion with its scheduled master clock, retaining observed overshoot",
            .pc_observation_boundary = "before instruction execution; end PC denotes arrival, not execution of that instruction",
            .result_semantics = "SHA-256 of configured physical WRAM bytes at end-PC observation; equality is not proof of equivalent game logic",
            .evidence_status = summary.evidence_status,
            .completed_jobs = summary.completed_jobs,
            .incomplete_jobs = summary.incomplete_jobs,
            .jobs_without_observed_deadline = summary.jobs_without_observed_deadline,
            .complete_job_and_deadline_observations = summary.complete_job_and_deadline_observations,
            .failure = if (observer.failure) |failure| @as(?[]const u8, @tagName(failure)) else null,
            .epoch_enabled = observer.enabled,
            .epoch_initial_partial = observer.epoch_initial_partial,
            .active_record_index = observer.active,
            .record_count = observer.count,
            .causal_bottleneck = "unknown",
            .sa1_potential = "unknown",
            .jobs = jobs[0..observer.count],
        };
        if (self.config.recipe.allow_initial_unmatched_end) {
            const prefix: ?WorkProbeExcludedPrefixEvidence = if (observer.excluded_initial_prefix) |event|
                .{ .prefix = event, .sequence_configured = self.config.recipe.sequence_u16_offset != null }
            else
                null;
            try writeExtendedJson(jws, base, .{
                .initial_unmatched_end_policy = "exclude_one_unknown_start_prefix_before_any_start",
                .excluded_initial_prefix = prefix,
            });
        } else try jws.write(base);
    }
};

const probe_test_recipe_json =
    \\{"schema_version":1,"start_pc":"0x008000","end_pc":"008010","result_wram_offset":"1ff00","result_bytes":256,"max_jobs":128,"loaded_rom_sha256":"0000000000000000000000000000000000000000000000000000000000000000"}
;
const probe_test_rom_sha256: [64]u8 = @splat('0');
const candidate_test_recipe_json =
    \\{"schema_version":1,"caller_pc":"0x008100","entry_pc":"008200","return_pc":"008104","loaded_rom_sha256":"0000000000000000000000000000000000000000000000000000000000000000"}
;

test "candidate recipe binds strict schema PCs ROM identity divisor and exact input bytes" {
    const gpa = testing.allocator;
    const loaded = try parseCandidateWindowRecipe(gpa, candidate_test_recipe_json, probe_test_rom_sha256, 2);
    try testing.expectEqual(@as(u24, 0x008100), loaded.config.caller_pc);
    try testing.expectEqual(@as(u24, 0x008200), loaded.config.entry_pc);
    try testing.expectEqual(@as(u24, 0x008104), loaded.config.return_pc);
    try testing.expectEqual(@as(u8, 2), loaded.config.divisor);
    const recipe_sha = sha256Hex(candidate_test_recipe_json);
    try testing.expectEqualSlices(u8, &recipe_sha, &loaded.recipe_sha256);
    try testing.expectError(error.CandidateWindowRomMismatch, parseCandidateWindowRecipe(gpa, candidate_test_recipe_json, @splat('1'), 2));
    try testing.expectError(error.ExperimentalAnchoredCpuSpeed, parseCandidateWindowRecipe(gpa, candidate_test_recipe_json, probe_test_rom_sha256, 3));
    const upper = try std.mem.replaceOwned(u8, gpa, candidate_test_recipe_json, &probe_test_rom_sha256, "A" ** 64);
    defer gpa.free(upper);
    const normalized = try parseCandidateWindowRecipe(gpa, upper, @splat('a'), 1);
    try testing.expectEqualStrings("a" ** 64, &normalized.loaded_rom_sha256);
    const padded = try gpa.alloc(u8, candidate_recipe_max_bytes + 1);
    defer gpa.free(padded);
    @memcpy(padded[0..candidate_test_recipe_json.len], candidate_test_recipe_json);
    @memset(padded[candidate_test_recipe_json.len..], ' ');
    _ = try parseCandidateWindowRecipe(gpa, padded[0..candidate_recipe_max_bytes], probe_test_rom_sha256, 1);
    try testing.expectError(error.CandidateWindowRecipeTooLarge, parseCandidateWindowRecipe(gpa, padded, probe_test_rom_sha256, 1));
}

test "candidate recipe rejects malformed fields ambiguous markers and unsafe return PCs" {
    const gpa = testing.allocator;
    const Case = struct { from: []const u8, to: []const u8, err: anyerror };
    const cases = [_]Case{
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":2", .err = error.UnsupportedCandidateWindowSchema },
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":1.0", .err = error.InvalidCandidateWindowFieldType },
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":1,\"divisor\":2", .err = error.UnknownCandidateWindowField },
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":1,\"schema_version\":1", .err = error.DuplicateField },
        .{ .from = "\"entry_pc\":\"008200\",", .to = "", .err = error.MissingCandidateWindowField },
        .{ .from = "\"008200\"", .to = "33280", .err = error.InvalidCandidateWindowFieldType },
        .{ .from = "008200", .to = "1000000", .err = error.InvalidCandidateWindowPc },
        .{ .from = "008200", .to = "+8200", .err = error.InvalidCandidateWindowPc },
        .{ .from = "008200", .to = "00_8200", .err = error.InvalidCandidateWindowPc },
        .{ .from = "008200", .to = "0x", .err = error.InvalidCandidateWindowPc },
        .{ .from = "008200", .to = "008100", .err = error.CandidateWindowAmbiguousPc },
        .{ .from = "008200", .to = "008104", .err = error.CandidateWindowAmbiguousPc },
        .{ .from = "008104", .to = "018104", .err = error.CandidateWindowReturnPc },
        .{ .from = "008104", .to = "008103", .err = error.CandidateWindowReturnPc },
        .{ .from = "0x008100", .to = "00fffc", .err = error.CandidateWindowReturnPc },
        .{ .from = &probe_test_rom_sha256, .to = "0", .err = error.InvalidCandidateWindowRomHash },
        .{ .from = &probe_test_rom_sha256, .to = "g" ** 64, .err = error.InvalidCandidateWindowRomHash },
    };
    for (cases) |case| {
        const bytes = try std.mem.replaceOwned(u8, gpa, candidate_test_recipe_json, case.from, case.to);
        defer gpa.free(bytes);
        try testing.expectError(case.err, parseCandidateWindowRecipe(gpa, bytes, probe_test_rom_sha256, 2));
    }
    try testing.expectError(error.CandidateWindowRecipeMustBeObject, parseCandidateWindowRecipe(gpa, "[]", probe_test_rom_sha256, 1));
    try testing.expectError(error.MissingCandidateWindowField, parseCandidateWindowRecipe(gpa, "{}", probe_test_rom_sha256, 1));
}

test "probe recipe accepts only bounded ROM-bound version one configuration" {
    const gpa = testing.allocator;
    const config = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    try testing.expectEqual(@as(u24, 0x8000), config.recipe.start_pc);
    try testing.expectEqual(@as(u24, 0x8010), config.recipe.end_pc);
    try testing.expectEqual(@as(u32, 0x1ff00), config.recipe.result_offset);
    try testing.expectEqual(@as(u16, 256), config.recipe.result_bytes);
    try testing.expectEqual(@as(u16, 128), config.recipe.max_jobs);
    const recipe_hash = sha256Hex(probe_test_recipe_json);
    try testing.expectEqualSlices(u8, &recipe_hash, &config.recipe_sha256);
    try testing.expectError(error.WorkProbeRomMismatch, parseWorkProbeRecipe(gpa, probe_test_recipe_json, @splat('1')));

    const upper = try std.mem.replaceOwned(u8, gpa, probe_test_recipe_json, &probe_test_rom_sha256, "A" ** 64);
    defer gpa.free(upper);
    const normalized = try parseWorkProbeRecipe(gpa, upper, @splat('a'));
    try testing.expectEqualStrings("a" ** 64, &normalized.loaded_rom_sha256);

    const padded = try gpa.alloc(u8, work_probe_recipe_max_bytes + 1);
    defer gpa.free(padded);
    @memcpy(padded[0..probe_test_recipe_json.len], probe_test_recipe_json);
    @memset(padded[probe_test_recipe_json.len..], ' ');
    _ = try parseWorkProbeRecipe(gpa, padded[0..work_probe_recipe_max_bytes], probe_test_rom_sha256);
    try testing.expectError(error.WorkProbeRecipeTooLarge, parseWorkProbeRecipe(gpa, padded, probe_test_rom_sha256));
}

test "probe recipe rejects unknown duplicate missing fields and malformed bounds" {
    const gpa = testing.allocator;
    const Case = struct { from: []const u8, to: []const u8, err: anyerror };
    const cases = [_]Case{
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":2", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":1,\"semantics_validated\":true", .err = error.UnknownWorkProbeField },
        .{ .from = "\"schema_version\":1", .to = "\"schema_version\":1,\"schema_version\":1", .err = error.DuplicateField },
        .{ .from = "\"start_pc\":\"0x008000\",", .to = "", .err = error.MissingWorkProbeField },
        .{ .from = "\"0x008000\"", .to = "32768", .err = error.InvalidWorkProbeFieldType },
        .{ .from = "0x008000", .to = "1000000", .err = error.InvalidWorkProbeHex },
        .{ .from = "0x008000", .to = "00_8000", .err = error.InvalidWorkProbeHex },
        .{ .from = "0x008000", .to = "+8000", .err = error.InvalidWorkProbeHex },
        .{ .from = "0x008000", .to = "0x", .err = error.InvalidWorkProbeHex },
        .{ .from = "008010", .to = "008000", .err = error.AmbiguousMarker },
        .{ .from = "1ff00", .to = "1ffff", .err = error.ResultRange },
        .{ .from = "1ff00", .to = "ffffffff", .err = error.ResultRange },
        .{ .from = "\"result_bytes\":256", .to = "\"result_bytes\":0", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = "\"result_bytes\":256", .to = "\"result_bytes\":257", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = "\"result_bytes\":256", .to = "\"result_bytes\":1.0", .err = error.InvalidWorkProbeFieldType },
        .{ .from = "\"result_bytes\":256", .to = "\"result_bytes\":\"1\"", .err = error.InvalidWorkProbeFieldType },
        .{ .from = "\"result_bytes\":256", .to = "\"result_bytes\":true", .err = error.InvalidWorkProbeFieldType },
        .{ .from = "\"max_jobs\":128", .to = "\"max_jobs\":0", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = "\"max_jobs\":128", .to = "\"max_jobs\":129", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = "\"max_jobs\":128", .to = "\"max_jobs\":-1", .err = error.WorkProbeIntegerOutOfRange },
        .{ .from = &probe_test_rom_sha256, .to = "00", .err = error.InvalidWorkProbeRomHash },
        .{ .from = &probe_test_rom_sha256, .to = "g" ** 64, .err = error.InvalidWorkProbeRomHash },
    };
    for (cases) |case| {
        const bytes = try std.mem.replaceOwned(u8, gpa, probe_test_recipe_json, case.from, case.to);
        defer gpa.free(bytes);
        try testing.expectError(case.err, parseWorkProbeRecipe(gpa, bytes, probe_test_rom_sha256));
    }
    try testing.expectError(error.WorkProbeRecipeMustBeObject, parseWorkProbeRecipe(gpa, "[]", probe_test_rom_sha256));
    try testing.expectError(error.MissingWorkProbeField, parseWorkProbeRecipe(gpa, "{}", probe_test_rom_sha256));
}


test "probe initial unmatched end policy requires a strict boolean and keeps recipe bindings" {
    const gpa = testing.allocator;
    const enabled_json = try std.mem.replaceOwned(u8, gpa, probe_test_recipe_json,
        "\"max_jobs\":128", "\"max_jobs\":128,\"allow_initial_unmatched_end\":true");
    defer gpa.free(enabled_json);
    const enabled = try parseWorkProbeRecipe(gpa, enabled_json, probe_test_rom_sha256);
    try testing.expect(enabled.recipe.allow_initial_unmatched_end);
    const enabled_hash = sha256Hex(enabled_json);
    try testing.expectEqualSlices(u8, &enabled_hash, &enabled.recipe_sha256);
    const legacy = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    try testing.expect(!legacy.recipe.allow_initial_unmatched_end);
    const disabled_json = try std.mem.replaceOwned(u8, gpa, enabled_json, "true", "false");
    defer gpa.free(disabled_json);
    const disabled = try parseWorkProbeRecipe(gpa, disabled_json, probe_test_rom_sha256);
    try testing.expect(!disabled.recipe.allow_initial_unmatched_end);
    for ([_][]const u8{ "0", "1", "1.0", "null", "\"true\"", "[]", "{}" }) |value| {
        const invalid = try std.mem.replaceOwned(u8, gpa, enabled_json, "true", value);
        defer gpa.free(invalid);
        try testing.expectError(error.InvalidWorkProbeFieldType, parseWorkProbeRecipe(gpa, invalid, probe_test_rom_sha256));
    }
    const duplicate = try std.mem.replaceOwned(u8, gpa, enabled_json, "\"allow_initial_unmatched_end\":true",
        "\"allow_initial_unmatched_end\":true,\"allow_initial_unmatched_end\":false");
    defer gpa.free(duplicate);
    try testing.expectError(error.DuplicateField, parseWorkProbeRecipe(gpa, duplicate, probe_test_rom_sha256));
    try testing.expectError(error.WorkProbeRomMismatch, parseWorkProbeRecipe(gpa, enabled_json, @splat('1')));
    const bad_range = try std.mem.replaceOwned(u8, gpa, enabled_json, "1ff00", "1ffff");
    defer gpa.free(bad_range);
    try testing.expectError(error.ResultRange, parseWorkProbeRecipe(gpa, bad_range, probe_test_rom_sha256));

    // Only the exact recipe digest differs when false is explicitly supplied.
    var disabled_same_digest = disabled;
    disabled_same_digest.recipe_sha256 = legacy.recipe_sha256;
    var observer = core.work_probe.Observer.init(legacy.recipe);
    observer.beginEpoch(true);
    const before = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(WorkProbeEvidence{ .config = &legacy, .observer = &observer }, .{})});
    defer gpa.free(before);
    const after = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(WorkProbeEvidence{ .config = &disabled_same_digest, .observer = &observer }, .{})});
    defer gpa.free(after);
    try testing.expectEqualStrings(before, after);
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, after, .{});
    defer parsed.deinit();
    const root = parsed.value.object;
    try testing.expect(!root.contains("initial_unmatched_end_policy"));
    try testing.expect(!root.contains("excluded_initial_prefix"));
    try testing.expect(!root.get("effective_config").?.object.contains("allow_initial_unmatched_end"));
}

test "probe opt-in JSON records only the excluded prefix end without completed-job credit" {
    const gpa = testing.allocator;
    var config = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    config.recipe.allow_initial_unmatched_end = true;
    for ([_]?u16{ null, 8 }) |sequence_offset| {
        config.recipe.sequence_u16_offset = sequence_offset;
        var observer = core.work_probe.Observer.init(config.recipe);
        observer.beginEpoch(false);
        var result: [256]u8 = @splat(0);
        result[8] = 0x34;
        result[9] = 0x12;
        // Serialize both the permitted-but-unobserved state and the event.
        for (0..2) |i| {
            if (i == 1) observer.onPc(config.recipe.end_pc, probeTestSnapshot(100, 20, 0, 0), &result);
            const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(WorkProbeEvidence{ .config = &config, .observer = &observer }, .{})});
            defer gpa.free(bytes);
            const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
            defer parsed.deinit();
            const root = parsed.value.object;
            try testing.expect(root.get("effective_config").?.object.get("allow_initial_unmatched_end").?.bool);
            try testing.expectEqual(sequence_offset != null, root.get("effective_config").?.object.contains("sequence_u16_offset"));
            try testing.expectEqualStrings("exclude_one_unknown_start_prefix_before_any_start", root.get("initial_unmatched_end_policy").?.string);
            try testing.expectEqual(@as(i64, 0), root.get("record_count").?.integer);
            try testing.expectEqual(@as(i64, 0), root.get("completed_jobs").?.integer);
            try testing.expectEqual(@as(i64, 0), root.get("incomplete_jobs").?.integer);
            try testing.expectEqualStrings("no_jobs_observed", root.get("evidence_status").?.string);
            try testing.expect(!root.get("epoch_initial_partial").?.bool);
            try testing.expectEqual(@as(usize, 0), root.get("jobs").?.array.items.len);
            const prefix = root.get("excluded_initial_prefix").?;
            if (i == 0) {
                try testing.expect(prefix == .null);
            } else {
                try testing.expectEqual(@as(usize, if (sequence_offset != null) 2 else 1), prefix.object.count());
                try testing.expectEqual(@as(i64, 100), prefix.object.get("end").?.object.get("master_clock").?.integer);
                try testing.expectEqual(sequence_offset != null, prefix.object.contains("sequence_at_end"));
                if (sequence_offset != null) try testing.expectEqual(@as(i64, 0x1234), prefix.object.get("sequence_at_end").?.integer);
            }
        }
        observer.onPc(config.recipe.start_pc, probeTestSnapshot(110, 30, 0, 0), &result);
        observer.onPc(config.recipe.end_pc, probeTestSnapshot(140, 60, 0, 0), &result);
        observer.onVBlank(1, 150, 150);
        try testing.expect(observer.failure == null);
        const summary = summariseWorkProbe(&observer);
        try testing.expectEqual(@as(usize, 1), summary.completed_jobs);
        try testing.expectEqual(@as(usize, 0), summary.incomplete_jobs);
        try testing.expectEqual(@as(usize, 1), summary.complete_job_and_deadline_observations);
    }
}

test "probe optional sequence offset is bounded and emits fields only when configured" {
    const gpa = testing.allocator;
    const enabled_json = try std.mem.replaceOwned(u8, gpa, probe_test_recipe_json,
        "\"max_jobs\":128", "\"max_jobs\":128,\"sequence_u16_offset\":8");
    defer gpa.free(enabled_json);
    const enabled = try parseWorkProbeRecipe(gpa, enabled_json, probe_test_rom_sha256);
    try testing.expectEqual(@as(?u16, 8), enabled.recipe.sequence_u16_offset);
    const legacy = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    try testing.expectEqual(@as(?u16, null), legacy.recipe.sequence_u16_offset);
    for ([_][]const u8{ "-1", "255", "256", "null", "true", "1.0", "\"8\"" }) |value| {
        const field = try std.fmt.allocPrint(gpa, "\"sequence_u16_offset\":{s}", .{value});
        defer gpa.free(field);
        const invalid = try std.mem.replaceOwned(u8, gpa, enabled_json, "\"sequence_u16_offset\":8", field);
        defer gpa.free(invalid);
        if (std.mem.eql(u8, value, "-1") or std.mem.eql(u8, value, "255") or std.mem.eql(u8, value, "256")) {
            try testing.expectError(error.WorkProbeIntegerOutOfRange, parseWorkProbeRecipe(gpa, invalid, probe_test_rom_sha256));
        } else try testing.expectError(error.InvalidWorkProbeFieldType, parseWorkProbeRecipe(gpa, invalid, probe_test_rom_sha256));
    }
    const short = try std.mem.replaceOwned(u8, gpa, enabled_json, "\"result_bytes\":256", "\"result_bytes\":9");
    defer gpa.free(short);
    try testing.expectError(error.WorkProbeIntegerOutOfRange, parseWorkProbeRecipe(gpa, short, probe_test_rom_sha256));
    const boundary = try std.mem.replaceOwned(u8, gpa, enabled_json, "\"result_bytes\":256", "\"result_bytes\":10");
    defer gpa.free(boundary);
    _ = try parseWorkProbeRecipe(gpa, boundary, probe_test_rom_sha256);
    var observer = core.work_probe.Observer.init(enabled.recipe);
    observer.beginEpoch(true);
    observer.count = 1;
    observer.records[0] = .{
        .index = 0, .start = probeTestSnapshot(100, 100, 0, 0),
        .sequence_at_start = 65535, .sequence_at_end = null,
    };
    for ([_]*const LoadedWorkProbe{ &legacy, &enabled }, 0..) |config, i| {
        const evidence: WorkProbeEvidence = .{ .config = config, .observer = &observer };
        const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(evidence, .{})});
        defer gpa.free(bytes);
        const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
        defer parsed.deinit();
        const effective = parsed.value.object.get("effective_config").?.object;
        const job = parsed.value.object.get("jobs").?.array.items[0].object;
        try testing.expectEqual(i == 1, effective.contains("sequence_u16_offset"));
        try testing.expectEqual(i == 1, job.contains("sequence_at_start"));
        try testing.expectEqual(i == 1, job.contains("sequence_at_end"));
        if (i == 1) {
            try testing.expectEqual(@as(i64, 8), effective.get("sequence_u16_offset").?.integer);
            try testing.expectEqual(@as(i64, 65535), job.get("sequence_at_start").?.integer);
            try testing.expect(job.get("sequence_at_end").? == .null);
        }
    }
}

test "anchored CPU initial-state JSON keeps legacy shape outside anchored mode" {
    const gpa = testing.allocator;
    var evidence: InitialStateEvidence = .{
        .source = "power_on", .explicit_state_requested = false, .explicit_srm_requested = false,
        .capture = .{
            .initial_frame = 0, .initial_master_clock = 16, .initial_scanline = 0,
            .initial_state_sha256 = @splat('0'), .sample_limit = 1, .frames_run = 1,
            .movie_entries_consumed = 0, .movie_input_complete = false, .movie_tail_complete = false,
        },
    };
    for (0..2) |i| {
        if (i == 1) evidence.capture.pre_intervention_state_sha256 = @as([64]u8, @splat('1'));
        const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(evidence, .{})});
        defer gpa.free(bytes);
        const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
        defer parsed.deinit();
        try testing.expectEqual(@as(usize, 8) + i, parsed.value.object.count());
        try testing.expectEqual(i == 1, parsed.value.object.contains("pre_intervention_serialized_machine_sha256"));
        try testing.expectEqualStrings("effective machine after state, save and movie anchor loading, before input feed", parsed.value.object.get("hash_scope").?.string);
        if (i == 1) try testing.expectEqualStrings("1" ** 64, parsed.value.object.get("pre_intervention_serialized_machine_sha256").?.string);
    }
}

test "candidate timing JSON preserves legacy shape and distinguishes requested inside speed from initial baseline" {
    const gpa = testing.allocator;
    var evidence: CpuTimingEvidence = .{
        .args = .{ .rom = "fixture.sfc", .experimental_anchored_cpu_speed = 2 },
        .capture = .{
            .initial_frame = 17, .initial_master_clock = 16, .initial_scanline = 0,
            .initial_state_sha256 = @splat('0'), .pre_intervention_state_sha256 = @as([64]u8, @splat('0')),
            .sample_limit = 1, .frames_run = 1,
            .movie_entries_consumed = 1, .movie_input_complete = true, .movie_tail_complete = true,
        },
    };
    for (0..2) |i| {
        if (i == 1) evidence.args.experimental_candidate_window = "window.json";
        const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(evidence, .{})});
        defer gpa.free(bytes);
        const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
        defer parsed.deinit();
        const object = parsed.value.object;
        try testing.expectEqual(@as(usize, 20) + i * 5, object.count());
        try testing.expectEqual(@as(i64, 2), object.get("speed_multiplier").?.integer);
        try testing.expectEqual(@as(i64, 1), object.get("actual_speed_multiplier").?.integer);
        try testing.expectEqual(i == 1, object.contains("requested_mode"));
        if (i == 1) {
            try testing.expectEqualStrings("candidate_window", object.get("requested_mode").?.string);
            try testing.expectEqual(@as(i64, 2), object.get("requested_inside_divisor").?.integer);
            try testing.expectEqual(@as(i64, 1), object.get("outside_divisor").?.integer);
            try testing.expectEqual(@as(i64, 1), object.get("initial_bus_divisor").?.integer);
        }
    }
    const loaded = try parseCandidateWindowRecipe(gpa, candidate_test_recipe_json, probe_test_rom_sha256, 2);
    const controller = try gpa.create(core.candidate_timing.Controller);
    defer gpa.destroy(controller);
    controller.* = try core.candidate_timing.Controller.init(loaded.config);
    controller.finish();
    const base = .{ .schema_version = @as(u32, 1) };
    const extended: CandidateReportEvidence(@TypeOf(base)) = .{
        .base = base,
        .candidate = .{ .loaded = &loaded, .controller = controller, .end_divisor_remainder = 1 },
    };
    const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(extended, .{})});
    defer gpa.free(bytes);
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
    defer parsed.deinit();
    try testing.expectEqual(@as(usize, 2), parsed.value.object.count());
    const candidate = parsed.value.object.get("candidate_timing_experiment").?.object;
    try testing.expectEqual(@as(i64, 2), candidate.get("requested_inside_divisor").?.integer);
    try testing.expectEqual(@as(i64, 1), candidate.get("outside_divisor").?.integer);
    try testing.expectEqual(@as(i64, 1), candidate.get("end_divisor_remainder").?.integer);
    try testing.expectEqual(@as(i64, 0), candidate.get("record_count").?.integer);
    try testing.expectEqual(@as(usize, 0), candidate.get("records").?.array.items.len);
    try testing.expect(candidate.get("failure").? == .null);
    try testing.expect(candidate.contains("unobserved_prefix"));
    try testing.expectEqualStrings(&loaded.recipe_sha256, candidate.get("input_recipe_sha256").?.string);
}

fn probeTestSnapshot(clock: u64, cpu: u64, gdma: u64, hdma: u64) core.work_probe.Snapshot {
    return .{ .frame = 1, .master_clock = clock, .cpu_master_cycles = cpu, .gdma_master_cycles = gdma, .hdma_master_cycles = hdma };
}

test "probe serialization preserves raw clocks digest signed accounting and incomplete records" {
    const gpa = testing.allocator;
    const config = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    var observer = core.work_probe.Observer.init(config.recipe);
    observer.beginEpoch(true);
    observer.count = 2;
    observer.active = 1;
    observer.records[0] = .{
        .index = 0,
        .start = probeTestSnapshot(100, 10, 0, 0),
        .end = probeTestSnapshot(230, 100, 20, 20),
        .result_sha256 = @as([32]u8, @splat(0xab)),
        .deadline = .{ .frame = 1, .scheduled_master_clock = 200, .observed_master_clock = 240 },
    };
    observer.records[1] = .{ .index = 1, .start = probeTestSnapshot(250, 120, 20, 20) };
    const evidence: WorkProbeEvidence = .{ .config = &config, .observer = &observer };
    const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(evidence, .{})});
    defer gpa.free(bytes);
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
    defer parsed.deinit();
    const root = parsed.value.object;
    try testing.expectEqualStrings("unvalidated", root.get("probe_semantics").?.string);
    try testing.expectEqualStrings("unvalidated", root.get("configured_deadline_semantics").?.string);
    try testing.expectEqualStrings("unknown", root.get("causal_bottleneck").?.string);
    try testing.expectEqualStrings("unknown", root.get("sa1_potential").?.string);
    try testing.expectEqualStrings(&config.recipe_sha256, root.get("recipe_sha256").?.string);
    try testing.expectEqualStrings(&probe_test_rom_sha256, root.get("effective_config").?.object.get("loaded_rom_sha256").?.string);
    const jobs = root.get("jobs").?.array.items;
    try testing.expectEqual(@as(usize, 2), jobs.len);
    const completed = jobs[0].object;
    try testing.expectEqualStrings("ab" ** 32, completed.get("result_sha256").?.string);
    try testing.expectEqualStrings("completed_after_configured_deadline", completed.get("completion_vs_configured_deadline").?.string);
    try testing.expectEqual(@as(i64, -30), completed.get("configured_deadline_margin_master_cycles").?.integer);
    try testing.expectEqual(@as(i64, 240), completed.get("configured_next_vblank_deadline").?.object.get("observed_master_clock").?.integer);
    const deltas = completed.get("measured_deltas").?.object;
    try testing.expectEqual(@as(i64, 130), deltas.get("elapsed_master_cycles").?.integer);
    try testing.expectEqual(@as(i64, 90), deltas.get("cpu_master_cycles").?.integer);
    try testing.expectEqual(@as(i64, 20), deltas.get("gdma_master_cycles").?.integer);
    try testing.expectEqual(@as(i64, 20), deltas.get("hdma_master_cycles").?.integer);
    try testing.expectEqual(@as(i64, 0), deltas.get("accounting_residual_master_cycles").?.integer);
    try testing.expect(deltas.get("accounting_matches").?.bool);
    const pending = jobs[1].object;
    for ([_][]const u8{ "end", "result_sha256", "configured_next_vblank_deadline", "measured_deltas", "configured_deadline_margin_master_cycles" }) |field| {
        try testing.expect(pending.get(field).? == .null);
    }
    try testing.expectEqualStrings("incomplete_job", pending.get("completion_vs_configured_deadline").?.string);
}

test "probe summary distinguishes absent incomplete and completed observations" {
    const config = try parseWorkProbeRecipe(testing.allocator, probe_test_recipe_json, probe_test_rom_sha256);
    var observer = core.work_probe.Observer.init(config.recipe);
    try testing.expectEqualStrings("epoch_not_started", summariseWorkProbe(&observer).evidence_status);
    observer.beginEpoch(false);
    try testing.expectEqualStrings("no_jobs_observed", summariseWorkProbe(&observer).evidence_status);
    observer.count = 1;
    observer.records[0] = .{ .index = 0, .start = probeTestSnapshot(100, 10, 0, 0) };
    const pending = summariseWorkProbe(&observer);
    try testing.expectEqualStrings("incomplete_jobs", pending.evidence_status);
    try testing.expectEqual(@as(usize, 1), pending.incomplete_jobs);
    try testing.expectEqual(@as(usize, 1), pending.jobs_without_observed_deadline);
    observer.records[0].end = probeTestSnapshot(110, 20, 0, 0);
    try testing.expectEqualStrings("deadline_boundaries_unobserved", summariseWorkProbe(&observer).evidence_status);
    observer.records[0].deadline = .{ .frame = 1, .scheduled_master_clock = 110, .observed_master_clock = 120 };
    const complete = summariseWorkProbe(&observer);
    try testing.expectEqualStrings("complete_observations_semantics_unvalidated", complete.evidence_status);
    try testing.expectEqual(@as(usize, 1), complete.complete_job_and_deadline_observations);
    observer.failure = .nested_start;
    try testing.expectEqualStrings("invalid", summariseWorkProbe(&observer).evidence_status);
}

test "probe failure invalidates interpretation while preserving raw evidence" {
    const gpa = testing.allocator;
    const config = try parseWorkProbeRecipe(gpa, probe_test_recipe_json, probe_test_rom_sha256);
    var observer = core.work_probe.Observer.init(config.recipe);
    observer.beginEpoch(false);
    observer.failure = .nested_start;
    observer.count = 1;
    observer.records[0] = .{ .index = 0, .start = probeTestSnapshot(100, 10, 0, 0), .end = probeTestSnapshot(110, 25, 0, 0) };
    const raw = probeDeltas(observer.records[0]).?;
    try testing.expectEqual(@as(i128, -5), raw.accounting_residual_master_cycles);
    try testing.expect(!raw.accounting_matches);
    const bytes = try std.fmt.allocPrint(gpa, "{f}", .{std.json.fmt(WorkProbeEvidence{ .config = &config, .observer = &observer }, .{})});
    defer gpa.free(bytes);
    const parsed = try std.json.parseFromSlice(std.json.Value, gpa, bytes, .{});
    defer parsed.deinit();
    const root = parsed.value.object;
    try testing.expectEqualStrings("invalid", root.get("evidence_status").?.string);
    try testing.expectEqualStrings("nested_start", root.get("failure").?.string);
    try testing.expectEqualStrings("unknown", root.get("causal_bottleneck").?.string);
    try testing.expectEqualStrings("unknown", root.get("sa1_potential").?.string);
    try testing.expectEqualStrings("invalid_observer_evidence", root.get("jobs").?.array.items[0].object.get("completion_vs_configured_deadline").?.string);
    observer.records[0].end = null;
    try testing.expect(probeDeltas(observer.records[0]) == null);
    try testing.expectEqual(ProbeDeadlineObservation.incomplete_job, probeDeadlineObservation(observer.records[0], false));
    observer.records[0].end = probeTestSnapshot(110, 20, 0, 0);
    try testing.expectEqual(ProbeDeadlineObservation.deadline_boundary_not_observed, probeDeadlineObservation(observer.records[0], false));
    observer.records[0].deadline = .{ .frame = 1, .scheduled_master_clock = 110, .observed_master_clock = 120 };
    try testing.expectEqual(ProbeDeadlineObservation.completed_at_or_before_configured_deadline, probeDeadlineObservation(observer.records[0], false));
}

/// Exclusive end in runFrame calls, known only after the last entry is
/// consumed. A per-poll safety budget is a cap, never an EOF substitute.
fn movieEnd(mov: ?util.movie.Movie, input_done: bool, frames_run: u64) ?u64 {
    const m = mov orelse return null;
    if (!input_done) return null;
    return frames_run + if (m.per_poll) @as(u64, m.tail_frames) else 0;
}

fn captureRunLimit(skip: u32, sample_limit: u32) u64 {
    // --frames 0 is an explicitly empty capture. Do not run a warm-up
    // whose samples will all be discarded; still emit metadata + unknown.
    return if (sample_limit == 0) 0 else @as(u64, skip) + sample_limit;
}

fn captureContinues(frames_run: u64, run_limit: u64, movie_end: ?u64) bool {
    return frames_run < run_limit and (movie_end == null or frames_run < movie_end.?);
}

fn validateEvidenceMovie(mov: ?util.movie.Movie) !void {
    if (mov) |m| if (m.lap_cell != 0) return error.UnvalidatedPerLapMovie;
}

fn validateReportStart(scanline: u32) !void {
    if (scanline != 0) return error.MidFrameReportStart;
}

/// An intervention can change the number of game updates per wall frame.
/// Constant masks on both ports avoid changing its button schedule as well.
fn validateAnchoredCpuMovie(mov: ?util.movie.Movie, run_limit: u64) !void {
    const m = mov orelse return error.ExperimentalAnchoredCpuMovieRequired;
    if (m.anchor == null or m.anchor.?.len == 0) return error.ExperimentalAnchoredCpuMovieRequired;
    if (m.per_poll or m.lap_cell != 0 or m.tail_frames != 0)
        return error.ExperimentalAnchoredCpuPerFrameRequired;
    if (m.start_srm != null) return error.ExperimentalAnchoredCpuExternalSave;
    if (run_limit == 0 or run_limit > 120 or m.frames.len != run_limit)
        return error.ExperimentalAnchoredCpuMovieBudget;
    for (m.frames[1..]) |buttons| {
        if (!std.mem.eql(u16, &buttons, &m.frames[0])) return error.ExperimentalAnchoredCpuChangingInput;
    }
}

fn validateAnchoredCpuStart(con: *const core.ProfilingConsole, m: util.movie.Movie) !void {
    if (con.cart.chip != .none) return error.ExperimentalCpuPlainCartRequired;
    try validateReportStart(con.scanline);
    if (con.bus.overclock != 1 or con.bus.oc_acc != 0)
        return error.ExperimentalAnchoredCpuBaselineTiming;
    if (con.bus.auto_fastrom) return error.ExperimentalAnchoredCpuBaselineTiming;
    if (con.bus.apu.master_last > con.bus.clock)
        return error.ExperimentalAnchoredCpuApuClockAhead;
    if (m.accuracy != 0 or m.rom_crc != con.cart.rom_crc or
        m.region != @as(u8, if (con.region == .pal) 1 else 0) or
        con.region != core.timing.regionFromHeaderByte(con.cart.header.region))
        return error.ExperimentalAnchoredCpuIdentity;
}

/// Called only AFTER all state/save/movie loading. Compare the effective
/// loaded machine, not the raw anchor container (older formats can load).
/// No timing field is written until every guard, including SHA, succeeds.
fn applyAnchoredCpuTiming(gpa: std.mem.Allocator, con: *core.ProfilingConsole, args: Args, mov: ?util.movie.Movie) ![64]u8 {
    const speed = args.experimental_anchored_cpu_speed orelse return error.ExperimentalAnchoredCpuSpeed;
    if (speed != 1 and speed != 2) return error.ExperimentalAnchoredCpuSpeed;
    const frames = args.frames orelse return error.ExperimentalAnchoredCpuMovieBudget;
    try validateAnchoredCpuMovie(mov, captureRunLimit(args.skip, frames));
    try validateAnchoredCpuStart(con, mov.?);
    const expected = args.experimental_anchor_state_sha256 orelse return error.ExperimentalAnchorHash;
    const state = try gpa.alloc(u8, core.ProfilingConsole.state_size);
    defer gpa.free(state);
    const pre_intervention_sha256 = sha256Hex(state[0..con.saveState(state)]);
    if (!std.mem.eql(u8, &pre_intervention_sha256, expected))
        return error.ExperimentalAnchoredCpuStateMismatch;
    // Candidate mode keeps the serialized machine at the verified 1x
    // baseline; the separate controller selects the per-step divisor.
    con.bus.overclock = if (args.experimental_candidate_window != null) 1 else speed;
    con.bus.oc_acc = 0;
    return pre_intervention_sha256;
}

fn validateReportBoundaries(count: u8) !void {
    if (count != 1) return error.UnsupportedReportBoundaries;
}

fn writeBottleneckReport(
    gpa: std.mem.Allocator,
    out: *std.Io.Writer,
    args: Args,
    con: *const core.ProfilingConsole,
    mov: ?util.movie.Movie,
    samples: []const profile.FrameSample,
    capture: CaptureMetadata,
    work_probe_config: ?*const LoadedWorkProbe,
    candidate_config: ?*const LoadedCandidateWindow,
) !void {
    const frames = try gpa.alloc(EvidenceFrame, samples.len);
    defer gpa.free(frames);
    var totals: CycleBuckets = .{};
    var accounting_errors: u64 = 0;
    var mismatched_intervals: usize = 0;
    var initial_partial_intervals: usize = 0;
    var no_poll_intervals: usize = 0;
    var input_poll_reads: u64 = 0;
    var no_poll_runs: usize = 0;
    var gap: usize = 0;
    var longest_gap: usize = 0;
    for (samples, frames, 0..) |s, *frame, i| {
        const buckets: CycleBuckets = .{
            .cpu_master_cycles = s.cpu_master_cycles,
            .gdma_master_cycles = s.gdma_master_cycles,
            .hdma_master_cycles = s.hdma_master_cycles,
            .elapsed_master_cycles = s.elapsed_master_cycles,
            .halted_master_cycles = s.halted_master_cycles,
            .stopped_master_cycles = s.stopped_master_cycles,
        };
        const accounted: i128 = @as(i128, s.cpu_master_cycles) + s.gdma_master_cycles + s.hdma_master_cycles;
        const residual: i128 = @as(i128, s.elapsed_master_cycles) - accounted;
        const matches = residual == 0 and s.accounting_errors == 0;
        frame.* = .{
            .sample_index = i,
            .emulated_frame_index = s.frame,
            .interval_start_master_clock = s.interval_start_master_clock,
            .interval_end_master_clock = s.interval_end_master_clock,
            .initial_partial = s.initial_partial,
            .input_poll_reads = s.input_poll_reads,
            .input_poll_observed = s.input_poll_reads != 0,
            .measured = buckets,
            .accounting_residual_master_cycles = residual,
            .accounting_matches = matches,
            .accounting_errors = s.accounting_errors,
            .heuristic_annotations = .{
                .work_master_cycles = s.work,
                .idle_master_cycles = s.idle,
                .interrupt_work_master_cycles = s.int_work,
                .main_work_master_cycles = s.main_work,
            },
        };
        inline for (std.meta.fields(CycleBuckets)) |field| {
            @field(totals, field.name) += @field(buckets, field.name);
        }
        accounting_errors += s.accounting_errors;
        input_poll_reads += s.input_poll_reads;
        if (!matches) mismatched_intervals += 1;
        if (s.initial_partial) initial_partial_intervals += 1;
        if (s.input_poll_reads == 0) {
            no_poll_intervals += 1;
            if (gap == 0) no_poll_runs += 1;
            gap += 1;
            longest_gap = @max(longest_gap, gap);
        } else gap = 0;
    }
    const rom_sha256 = sha256Hex(con.cart.rom);
    const master_hz = if (con.region == .pal) core.timing.pal_master_hz else core.timing.ntsc_master_hz;
    const MovieIdentity = struct {
        normalized_ymv_sha256: []const u8,
        identity_scope: []const u8 = "canonical encoded movie including anchor; excludes optional start-save sidecar",
        input_kind: []const u8,
        entries: usize,
        entries_consumed: usize,
        tail_frames: u32,
        rom_crc32: u32,
        core_accuracy_tag: u8,
        region_tag: u8,
        lap_cell: u16,
        anchor_present: bool,
        start_save_sidecar_sha256: ?[]const u8,
        end_frame_hash_recorded: bool,
        end_audio_hash_recorded: bool,
        input_complete: bool,
        tail_complete: bool,
        synchronization: []const u8 = "sync_unverified",
        synchronization_reason: []const u8 = "Report capture does not compare movie end framebuffer or audio hashes; EOF alone does not verify synchronization.",
    };
    var movie_sha256: [64]u8 = undefined;
    var sidecar_sha256: [64]u8 = undefined;
    var movie_identity: ?MovieIdentity = null;
    if (mov) |m| {
        const encoded = try util.movie.encode(gpa, m);
        defer gpa.free(encoded);
        movie_sha256 = sha256Hex(encoded);
        if (m.start_srm) |save| sidecar_sha256 = sha256Hex(save);
        movie_identity = .{
            .normalized_ymv_sha256 = &movie_sha256,
            .input_kind = if (m.lap_cell != 0) "per_lap" else if (m.per_poll) "per_poll_frame_latch" else "per_frame",
            .entries = m.frames.len,
            .entries_consumed = capture.movie_entries_consumed,
            .tail_frames = m.tail_frames,
            .rom_crc32 = m.rom_crc,
            .core_accuracy_tag = m.accuracy,
            .region_tag = m.region,
            .lap_cell = m.lap_cell,
            .anchor_present = m.anchor != null,
            .start_save_sidecar_sha256 = if (m.start_srm != null) &sidecar_sha256 else null,
            .end_frame_hash_recorded = m.end_frame_hash != 0,
            .end_audio_hash_recorded = m.end_audio_hash != 0,
            .input_complete = capture.movie_input_complete,
            .tail_complete = capture.movie_tail_complete,
        };
    }
    const initial_source: []const u8 = if (mov != null and mov.?.anchor != null)
        "movie_anchor"
    else if (args.state != null)
        "explicit_save_state"
    else
        "power_on";
    const stop_reason: []const u8 = if (capture.movie_tail_complete)
        "movie_eof_and_tail"
    else if (args.frames != null)
        "requested_frame_cap"
    else if (mov != null)
        "movie_safety_budget_exhausted"
    else
        "default_frame_cap";
    const report = .{
        .schema = "yamabuki.bottleneck-evidence",
        .schema_version = evidence_schema_version,
        .source = .{
            .repository = "https://github.com/oldmachines/yamabuki",
            .upstream_base_sha = evidence_source_base_sha,
            .phase1_base_sha = evidence_phase1_base_sha,
            .phase2a_base_sha = evidence_phase2a_base_sha,
            .collector_revision = if (args.experimental_candidate_window != null) @as([]const u8, "candidate-window-counterfactual-experimental-uncommitted") else if (args.experimental_anchored_cpu_speed != null) @as([]const u8, "anchored-cpu-counterfactual-experimental-uncommitted") else "cpu-only-counterfactual-phase2b-experimental-uncommitted",
            .exact_modified_tree_revision = @as(?[]const u8, null),
            .modified_from_upstream = true,
        },
        .cpu_timing_experiment = CpuTimingEvidence{ .args = args, .capture = capture },
        .rom = .{
            .sha256 = @as([]const u8, &rom_sha256),
            .sha256_scope = "loaded post-patch image after copier-header stripping and power-of-two mirror padding",
            .crc32 = con.cart.rom_crc,
            .crc32_scope = "loaded post-patch image after copier-header stripping, before mirror padding",
            .padded_bytes = con.cart.rom.len,
            .title = std.mem.trim(u8, &con.cart.header.title, " \x00"),
            .mapping = @tagName(con.cart.header.mapping),
            .chip = @tagName(con.cart.chip),
        },
        .settings = .{
            .core = "fast",
            .region = @tagName(con.region),
            .master_clock_hz = master_hz,
            .nominal_full_frame_master_cycles = @as(u64, con.linesPerFrame()) * core.timing.cycles_per_line,
            .patch_requested = args.patch != null,
            .auto_patch_requested = args.auto_patch,
            .auto_fastrom_requested = args.auto_fastrom,
            .auto_fastrom_enabled = con.bus.auto_fastrom,
            .cpu_overclock_divisor = con.bus.overclock,
            .rendering = "enabled",
        },
        .initial_state = InitialStateEvidence{
            .source = initial_source,
            .capture = capture,
            .explicit_state_requested = args.state != null,
            .explicit_srm_requested = args.srm != null,
        },
        .capture = .{
            .skip_frames_requested = args.skip,
            .sample_frame_cap = capture.sample_limit,
            .frame_cap_explicit = args.frames != null,
            .run_frames_completed = capture.frames_run,
            .sampled_intervals = samples.len,
            .sample_frame_cap_reached = samples.len == capture.sample_limit,
            .skip_completed = capture.frames_run >= args.skip,
            .stop_reason = stop_reason,
            .sample_first_emulated_frame = if (samples.len != 0) @as(?u64, samples[0].frame) else null,
            .sample_last_emulated_frame = if (samples.len != 0) @as(?u64, samples[samples.len - 1].frame) else null,
            .sample_start_master_clock = if (samples.len != 0) @as(?u64, samples[0].interval_start_master_clock) else null,
            .sample_end_master_clock = if (samples.len != 0) @as(?u64, samples[samples.len - 1].interval_end_master_clock) else null,
            .boundary = "VBlank start; whole instruction and DMA overshoot remains visible in measured intervals",
            .epoch = "Statistics reset at skipped VBlank boundary; machine state and live call context preserved; open calls are truncated to the epoch.",
            .coverage = if (args.usage_map_out != null) @as([]const u8, "whole capture including skipped frames; separate from measured epoch") else "not_requested",
        },
        .movie = movie_identity,
        .work_probes = if (work_probe_config) |config| @as(?WorkProbeEvidence, .{
            .config = config,
            .observer = con.work_probe.?,
        }) else null,
        .summary = .{
            .measured = totals,
            .observed_seconds = @as(f64, @floatFromInt(totals.elapsed_master_cycles)) / @as(f64, @floatFromInt(master_hz)),
            .accounting_errors = accounting_errors,
            .accounting_mismatched_intervals = mismatched_intervals,
            .accounting_matches_observed_clock = samples.len != 0 and mismatched_intervals == 0,
            .initial_partial_intervals = initial_partial_intervals,
            .input_poll_proxy = .{
                .classification = classifyPollEvidence(samples),
                .input_poll_reads = input_poll_reads,
                .intervals_with_poll = samples.len - no_poll_intervals,
                .intervals_without_poll = no_poll_intervals,
                .no_poll_runs = no_poll_runs,
                .longest_no_poll_run = longest_gap,
                .meaning = "Raw controller-register reads in each measured interval, not unique polls, visible slowdown or game-logic completion.",
            },
        },
        .interpretation = .{
            .causal_bottleneck = "unknown",
            .sa1_potential = "unknown",
            .reasons = [_][]const u8{
                "Scene labels, game-logic cadence and visible slowdown have not been validated.",
                "Input polling can continue in interrupts during main-loop overload or be absent by design.",
                "SA-1 relocation, transfer cost, memory sharing and synchronization feasibility have not been validated.",
                "A single report does not establish a controlled CPU timing response; no calibrated confidence model is included.",
            },
        },
        .measurement_semantics = .{
            .units = "emulated master cycles, not host CPU time",
            .exclusive_buckets = "CPU includes running and halted S-CPU time, excludes GDMA; HDMA is measured separately.",
            .halted_subsets = "halted_master_cycles is a CPU subset; stopped_master_cycles is a halted subset; neither is additive.",
            .heuristic_annotations = "Work/idle and main/interrupt work are delayed heuristic attribution; not measured per-frame partitions and not additive to exclusive buckets.",
            .coprocessors = "Only S-CPU and its DMA timing are partitioned; cartridge coprocessor and PPU throughput are not assessed.",
            .no_poll_runs = "All lengths are retained; no run length is automatically classified as loading, transition or slowdown.",
            .input_feed = "Per-poll movies use the existing once-per-runFrame poll latch, not an instruction-level input event stream.",
        },
        .frames = frames,
    };
    if (candidate_config) |config| {
        const extended: CandidateReportEvidence(@TypeOf(report)) = .{
            .base = report,
            .candidate = .{
                .loaded = config,
                .controller = con.candidate_timing.?,
                .end_divisor_remainder = con.bus.oc_acc,
            },
        };
        try out.print("{f}\n", .{std.json.fmt(extended, .{})});
    } else try out.print("{f}\n", .{std.json.fmt(report, .{})});
    try out.flush();
}

test "evidence reports cadence proxies without a CPU or SA-1 verdict" {
    const alternating = [_]profile.FrameSample{
        .{ .frame = 0, .work = 1, .idle = 999, .lag = false, .input_poll_reads = 1 },
        .{ .frame = 1, .work = 1, .idle = 999, .lag = true },
        .{ .frame = 2, .work = 1, .idle = 999, .lag = false, .input_poll_reads = 4 },
    };
    try testing.expectEqual(PollEvidence.input_poll_gaps_observed, classifyPollEvidence(&alternating));
    try testing.expectEqual(PollEvidence.no_samples, classifyPollEvidence(&.{}));
    try testing.expectEqual(PollEvidence.no_input_poll_signal, classifyPollEvidence(alternating[1..2]));
    try testing.expectEqual(PollEvidence.input_poll_every_sampled_interval, classifyPollEvidence(alternating[0..1]));
}

test "movie capture stops at consumed EOF plus tail, not the safety budget" {
    const movie: util.movie.Movie = .{
        .accuracy = 0,
        .region = 0,
        .rom_crc = 0,
        .end_frame_hash = 0,
        .end_audio_hash = 0,
        .frames = &.{},
        .per_poll = true,
        .tail_frames = 3,
    };
    try testing.expectEqual(@as(?u64, null), movieEnd(movie, false, 8));
    try testing.expectEqual(@as(?u64, 11), movieEnd(movie, true, 8));
    try testing.expectEqual(@as(?u64, 3), movieEnd(movie, true, 0));
    try testing.expectEqual(@as(?u64, null), movieEnd(null, true, 8));
    try validateEvidenceMovie(movie);
    var per_lap = movie;
    per_lap.lap_cell = 0x1234;
    try testing.expectError(error.UnvalidatedPerLapMovie, validateEvidenceMovie(per_lap));
}

test "empty capture and movie EOF before skip never extend the movie" {
    try testing.expectEqual(@as(u64, 0), captureRunLimit(300, 0));
    try testing.expect(!captureContinues(0, captureRunLimit(300, 0), null));
    // An EOF at frame 2 must stop even when the requested skip is 300.
    const limit = captureRunLimit(300, 12);
    try testing.expect(captureContinues(1, limit, 2));
    try testing.expect(!captureContinues(2, limit, 2));
    try testing.expect(!captureContinues(12, 12, 20));
    // User-controlled u32 skip + frame count must not overflow u32.
    try testing.expectEqual(@as(u64, 8_589_934_590), captureRunLimit(0xFFFF_FFFF, 0xFFFF_FFFF));
}

test "report requires frame-boundary starts for a well-defined sample epoch" {
    try validateReportStart(0);
    try testing.expectError(error.MidFrameReportStart, validateReportStart(1));
    try testing.expectError(error.MidFrameReportStart, validateReportStart(250));
    try validateReportBoundaries(1);
    try testing.expectError(error.UnsupportedReportBoundaries, validateReportBoundaries(0));
    try testing.expectError(error.UnsupportedReportBoundaries, validateReportBoundaries(2));
}


test "anchored CPU movie refuses missing anchor polling changing inputs sidecars and budget mismatch" {
    var anchor = [_]u8{1};
    var frames = [_][2]u16{ .{ 0x80, 0x10 }, .{ 0x80, 0x10 } };
    const movie: util.movie.Movie = .{
        .accuracy = 0, .region = 0, .rom_crc = 0,
        .end_frame_hash = 0, .end_audio_hash = 0,
        .frames = &frames, .anchor = &anchor,
    };
    try validateAnchoredCpuMovie(movie, 2);
    try testing.expectError(error.ExperimentalAnchoredCpuMovieRequired, validateAnchoredCpuMovie(null, 2));
    var invalid = movie;
    invalid.anchor = null;
    try testing.expectError(error.ExperimentalAnchoredCpuMovieRequired, validateAnchoredCpuMovie(invalid, 2));
    invalid = movie;
    invalid.per_poll = true;
    try testing.expectError(error.ExperimentalAnchoredCpuPerFrameRequired, validateAnchoredCpuMovie(invalid, 2));
    invalid = movie;
    invalid.lap_cell = 0x1234;
    try testing.expectError(error.ExperimentalAnchoredCpuPerFrameRequired, validateAnchoredCpuMovie(invalid, 2));
    invalid = movie;
    invalid.tail_frames = 1;
    try testing.expectError(error.ExperimentalAnchoredCpuPerFrameRequired, validateAnchoredCpuMovie(invalid, 2));
    invalid = movie;
    invalid.start_srm = &anchor;
    try testing.expectError(error.ExperimentalAnchoredCpuExternalSave, validateAnchoredCpuMovie(invalid, 2));
    for ([_]u64{ 0, 1, 3, 121 }) |limit|
        try testing.expectError(error.ExperimentalAnchoredCpuMovieBudget, validateAnchoredCpuMovie(movie, limit));
    // Each pad independently must be constant.
    frames[1][0] ^= 1;
    try testing.expectError(error.ExperimentalAnchoredCpuChangingInput, validateAnchoredCpuMovie(movie, 2));
    frames[1][0] ^= 1;
    frames[1][1] ^= 1;
    try testing.expectError(error.ExperimentalAnchoredCpuChangingInput, validateAnchoredCpuMovie(movie, 2));
}

test "anchored CPU state guards precede mutation and loaded 1x preserves serialized identity" {
    const gpa = testing.allocator;
    // Minimal, local plain LoROM fixture. This test loads/serializes states;
    // it never executes a CPU instruction or depends on a commercial ROM.
    const rom = try gpa.alloc(u8, 0x8000);
    defer gpa.free(rom);
    @memset(rom, 0);
    rom[0] = 0x80; // BRA -2, valid reset target for header detection.
    rom[1] = 0xFE;
    const header = rom[0x7FC0..][0..64];
    @memcpy(header[0..21], "ANCHORED CPU TEST    ");
    header[0x15] = 0x20;
    header[0x17] = 5;
    std.mem.writeInt(u16, header[0x1C..0x1E], 0x0F0F, .little);
    std.mem.writeInt(u16, header[0x1E..0x20], 0xF0F0, .little);
    std.mem.writeInt(u16, rom[0x7FFC..0x7FFE], 0x8000, .little);
    const con = try gpa.create(core.ProfilingConsole);
    defer gpa.destroy(con);
    con.init(try core.Cartridge.load(gpa, rom));
    defer con.cart.deinit(gpa);
    con.frame = 17;
    con.bus.wram.data[42] = 0xA5;
    const anchor = try gpa.alloc(u8, core.ProfilingConsole.state_size);
    defer gpa.free(anchor);
    _ = con.saveState(anchor);
    const expected = sha256Hex(anchor);
    var frames = [_][2]u16{ .{ 0, 0 }, .{ 0, 0 } };
    const movie: util.movie.Movie = .{
        .accuracy = 0, .region = 0, .rom_crc = con.cart.rom_crc,
        .end_frame_hash = 0, .end_audio_hash = 0,
        .frames = &frames, .anchor = anchor,
    };
    var args: Args = .{
        .rom = "fixture.sfc", .bottleneck_report = true, .work_probe = "recipe.json",
        .experimental_anchored_cpu_speed = 1, .experimental_anchor_state_sha256 = &expected,
        .skip = 1, .frames = 1, .n_movies = 1,
    };
    con.bus.overclock = 2;
    try testing.expectError(error.ExperimentalAnchoredCpuBaselineTiming, applyAnchoredCpuTiming(gpa, con, args, movie));
    try testing.expectEqual(@as(u8, 2), con.bus.overclock);
    con.bus.overclock = 1;
    con.bus.oc_acc = 1;
    try testing.expectError(error.ExperimentalAnchoredCpuBaselineTiming, applyAnchoredCpuTiming(gpa, con, args, movie));
    try testing.expectEqual(@as(u32, 1), con.bus.oc_acc);
    con.bus.oc_acc = 0;
    con.scanline = 1;
    try testing.expectError(error.MidFrameReportStart, applyAnchoredCpuTiming(gpa, con, args, movie));
    con.scanline = 0;
    con.bus.apu.master_last = con.bus.clock + 1;
    try testing.expectError(error.ExperimentalAnchoredCpuApuClockAhead, applyAnchoredCpuTiming(gpa, con, args, movie));
    con.bus.apu.master_last = 0;
    var wrong_movie = movie;
    wrong_movie.region = 1;
    try testing.expectError(error.ExperimentalAnchoredCpuIdentity, applyAnchoredCpuTiming(gpa, con, args, wrong_movie));
    wrong_movie = movie;
    wrong_movie.accuracy = 1;
    try testing.expectError(error.ExperimentalAnchoredCpuIdentity, applyAnchoredCpuTiming(gpa, con, args, wrong_movie));
    wrong_movie = movie;
    wrong_movie.rom_crc ^= 1;
    try testing.expectError(error.ExperimentalAnchoredCpuIdentity, applyAnchoredCpuTiming(gpa, con, args, wrong_movie));
    args.experimental_anchor_state_sha256 = "0" ** 64;
    args.experimental_anchored_cpu_speed = 2;
    try testing.expectError(error.ExperimentalAnchoredCpuStateMismatch, applyAnchoredCpuTiming(gpa, con, args, movie));
    try testing.expectEqual(@as(u8, 1), con.bus.overclock);
    try testing.expectEqual(@as(u32, 0), con.bus.oc_acc);
    args.experimental_anchor_state_sha256 = &expected;
    // Simulate stale pre-load state. Only loading the anchor restores both
    // the timing baseline and the machine bytes required by the SHA guard.
    con.bus.overclock = 2;
    con.bus.oc_acc = 1;
    con.bus.wram.data[42] = 0;
    try con.loadState(anchor);
    args.experimental_anchored_cpu_speed = 1;
    const pre = try applyAnchoredCpuTiming(gpa, con, args, movie);
    try testing.expectEqualSlices(u8, &expected, &pre);
    const effective = try gpa.alloc(u8, core.ProfilingConsole.state_size);
    defer gpa.free(effective);
    _ = con.saveState(effective);
    try testing.expectEqualSlices(u8, anchor, effective);
    args.experimental_anchored_cpu_speed = 2;
    args.experimental_candidate_window = "window.json";
    const window_pre = try applyAnchoredCpuTiming(gpa, con, args, movie);
    try testing.expectEqualSlices(u8, &expected, &window_pre);
    try testing.expectEqual(@as(u8, 1), con.bus.overclock);
    try testing.expectEqual(@as(u32, 0), con.bus.oc_acc);
    const window_config = try parseCandidateWindowRecipe(gpa, candidate_test_recipe_json, probe_test_rom_sha256, 2);
    const controller = try gpa.create(core.candidate_timing.Controller);
    defer gpa.destroy(controller);
    controller.* = try core.candidate_timing.Controller.init(window_config.config);
    con.candidate_timing = controller;
    _ = con.saveState(effective);
    try testing.expectEqualSlices(u8, anchor, effective);
    const window_initial_sha = sha256Hex(effective);
    try testing.expectEqualSlices(u8, &expected, &window_initial_sha);
    con.candidate_timing = null;
    args.experimental_candidate_window = null;
    _ = try applyAnchoredCpuTiming(gpa, con, args, movie);
    try testing.expectEqual(@as(u8, 2), con.bus.overclock);
    try testing.expectEqual(@as(u32, 0), con.bus.oc_acc);
    _ = con.saveState(effective);
    var changed_bytes: usize = 0;
    for (anchor, effective) |before, after| {
        if (before == after) continue;
        changed_bytes += 1;
        try testing.expectEqual(@as(u8, 1), before);
        try testing.expectEqual(@as(u8, 2), after);
    }
    try testing.expectEqual(@as(usize, 1), changed_bytes);
    // Restoring 1x after the intervention is again byte-identical: the
    // helper changed no other serialized field or scheduling state.
    con.bus.overclock = 1;
    _ = con.saveState(effective);
    try testing.expectEqualSlices(u8, anchor, effective);
}

pub fn runReport(
    io: std.Io,
    gpa: std.mem.Allocator,
    out: *std.Io.Writer,
    json_out: *std.Io.Writer,
    args: Args,
    cart: core.Cartridge,
    mov: ?util.movie.Movie,
) !void {
    if (args.bottleneck_report) validateEvidenceMovie(mov) catch {
        try out.print("error: --bottleneck-report does not support per-lap movies; their input staging and synchronization are unvalidated. Use a per-frame or per-poll movie.\n", .{});
        try out.flush();
        std.process.exit(2);
    };
    const want = args.frames orelse if (mov != null)
        @max(1, @as(u32, @intCast(util.movie.Feed.budget(mov))) -| args.skip)
    else
        report_frames_default;

    if (args.experimental_anchored_cpu_speed != null) validateAnchoredCpuMovie(mov, captureRunLimit(args.skip, want)) catch |err| {
        try out.print("error: --experimental-anchored-cpu-speed requires an anchored per-frame movie with constant masks, no external save, and exactly skip+frames entries (1..120): {s}\n", .{@errorName(err)});
        try out.flush();
        return err;
    };
    const con = try gpa.create(core.ProfilingConsole);
    con.init(cart);
    if (args.experimental_cpu_speed) |speed| {
        // The CLI admits only plain power-on captures. Do not alter SA-1 or
        // any other chip; DMA-owned accesses bypass this divisor in Bus.
        if (cart.chip != .none) return error.ExperimentalCpuPlainCartRequired;
        con.bus.overclock = speed;
        con.bus.oc_acc = 0;
    }
    if (args.auto_fastrom) con.bus.enableAutoFastrom();
    if (args.state) |spath| try loadStateInto(io, gpa, out, con, spath);
    try applyStartSave(io, gpa, con, args, mov, out);
    try anchorMovie(con, mov, "movie", out);
    validateReportStart(con.scanline) catch {
        try out.print("error: report capture requires a frame-boundary start (scanline 0); mid-frame states and movie anchors are unsupported. Use a frame-boundary save state or movie.\n", .{});
        try out.flush();
        std.process.exit(2);
    };
    const pre_intervention_state_sha256: ?[64]u8 = if (args.experimental_anchored_cpu_speed != null)
        applyAnchoredCpuTiming(gpa, con, args, mov) catch |err| {
            try out.print("error: --experimental-anchored-cpu-speed refused the loaded anchor before changing CPU timing: {s}\n", .{@errorName(err)});
            try out.flush();
            return err;
        }
    else
        null;
    const initial_cpu_divisor = con.bus.overclock;
    const initial_frame = con.frame;
    const initial_clock = con.bus.clock;
    const initial_scanline = con.scanline;
    var initial_state_sha256: [64]u8 = undefined;
    if (args.bottleneck_report) {
        const state = try gpa.alloc(u8, core.ProfilingConsole.state_size);
        defer gpa.free(state);
        initial_state_sha256 = sha256Hex(state[0..con.saveState(state)]);
    }

    // Attach only after the anchored state passed every guard and its 1x
    // identity was captured. This controller has whole-run lifetime and is
    // deliberately independent of the profiler's skipped-frame epoch reset.
    var candidate_config: ?LoadedCandidateWindow = null;
    var candidate_controller: ?*core.candidate_timing.Controller = null;
    defer if (candidate_controller) |controller| {
        con.candidate_timing = null;
        gpa.destroy(controller);
    };
    if (args.experimental_candidate_window) |path| {
        const bytes = std.Io.Dir.cwd().readFileAlloc(io, path, gpa, .limited(candidate_recipe_max_bytes)) catch |err| {
            try out.print("error: cannot read --experimental-candidate-window recipe '{s}' (maximum 16 KiB): {s}\n", .{ path, @errorName(err) });
            try out.flush();
            return err;
        };
        defer gpa.free(bytes);
        candidate_config = parseCandidateWindowRecipe(gpa, bytes, sha256Hex(con.cart.rom), args.experimental_anchored_cpu_speed.?) catch |err| {
            try out.print("error: invalid --experimental-candidate-window recipe '{s}': {s}\n", .{ path, @errorName(err) });
            try out.flush();
            return err;
        };
        const controller = try gpa.create(core.candidate_timing.Controller);
        candidate_controller = controller;
        controller.* = try core.candidate_timing.Controller.init(candidate_config.?.config);
        con.candidate_timing = controller;
    }

    // The observer is diagnostic-only and attached only after all machine
    // loading and frame-boundary checks. Warm-up starts its epoch inside the
    // same Console boundary reset used by the physical profiler.
    var work_probe_config: ?LoadedWorkProbe = null;
    var work_probe_observer: ?*core.work_probe.Observer = null;
    defer if (work_probe_observer) |observer| gpa.destroy(observer);
    if (args.work_probe) |path| {
        const bytes = std.Io.Dir.cwd().readFileAlloc(io, path, gpa, .limited(work_probe_recipe_max_bytes)) catch |err| {
            try out.print("error: cannot read --work-probe recipe '{s}' (maximum 16 KiB): {s}\n", .{ path, @errorName(err) });
            try out.flush();
            return err;
        };
        defer gpa.free(bytes);
        work_probe_config = parseWorkProbeRecipe(gpa, bytes, sha256Hex(con.cart.rom)) catch |err| {
            try out.print("error: invalid --work-probe recipe '{s}': {s}\n", .{ path, @errorName(err) });
            try out.flush();
            return err;
        };
        const observer = try gpa.create(core.work_probe.Observer);
        observer.* = core.work_probe.Observer.init(work_probe_config.?.recipe);
        work_probe_observer = observer;
        con.work_probe = observer;
        if (args.skip == 0) observer.beginEpoch(true);
    }

    // Coverage wants the boot code too, so the map is attached before the
    // skipped frames run, not after.
    var umap: core.usage_map.UsageMap = undefined;
    if (args.usage_map_out != null or args.call_graph_out != null) {
        const bytes = try gpa.alloc(u8, core.usage_map.cpu_map_len);
        @memset(bytes, 0);
        umap = .{ .bytes = bytes };
        con.usage = &umap;
    }

    var samples: std.array_list.Managed(profile.FrameSample) = .init(gpa);
    try samples.ensureTotalCapacity(want);
    con.prof.census_on = true;
    // A runFrame ends after VBlank, so resetting here after `skip` calls
    // would discard the start of the first measured VBlank interval. Reset
    // at the boundary itself, while retaining emulated state and boot coverage.
    if (args.skip != 0) con.profile_reset_after_frame = initial_frame + args.skip - 1;

    var drain: [4096]i16 = undefined;
    var feed: util.movie.Feed = .init(mov);
    const run_limit = captureRunLimit(args.skip, want);
    var frames_run: u64 = 0;
    // Advance the feed after each frame as well as before the first one.
    // This accounts for the final poll before deciding whether EOF was
    // reached, without executing an extra released-input frame.
    feed.step(con, 0);
    var movie_end: ?u64 = movieEnd(mov, feed.done(), frames_run);
    while (captureContinues(frames_run, run_limit, movie_end)) {
        con.runFrame();
        if (candidate_controller) |controller| if (controller.failure) |failure| {
            try out.print("error: candidate CPU timing controller rejected capture: {s}; no evidence JSON is emitted\n", .{@tagName(failure)});
            try out.flush();
            return error.CandidateWindowCaptureRejected;
        };
        if ((args.experimental_cpu_speed != null or args.experimental_anchored_cpu_speed != null) and con.bus.dma_apu_touched) {
            try out.print("error: experimental CPU timing encountered unsupported APU-port DMA/HDMA; inherited APU clock rewind behavior is unvalidated, so no evidence JSON is emitted\n", .{});
            try out.flush();
            std.process.exit(2);
        }
        validateReportBoundaries(con.profile_boundaries_this_run) catch {
            try out.print("error: report capture encountered {} VBlank boundaries in one runFrame; changing or missing VBlank boundaries are unsupported (for example, a live overscan change).\n", .{con.profile_boundaries_this_run});
            try out.flush();
            std.process.exit(2);
        };
        while (con.readAudio(&drain) != 0) {} // keep the ring from backing up
        if (con.takeProfile()) |s| {
            if (frames_run >= args.skip) samples.appendAssumeCapacity(s);
        }
        frames_run += 1;
        feed.step(con, @intCast(frames_run));
        if (movie_end == null) movie_end = movieEnd(mov, feed.done(), frames_run);
    }
    if (candidate_controller) |controller| {
        controller.finish();
        if (controller.failure) |failure| {
            try out.print("error: candidate CPU timing controller rejected final capture: {s}; no evidence JSON is emitted\n", .{@tagName(failure)});
            try out.flush();
            return error.CandidateWindowCaptureRejected;
        }
    }

    if (args.call_graph_out) |path| {
        var seeds: std.array_list.Managed(u24) = .init(gpa);
        defer seeds.deinit();
        for (&con.prof.routines) |*r| {
            if (r.entry == profile.Routine.empty) continue;
            try seeds.append(@intCast(r.entry & 0xFF_FFFF));
        }
        var g = try core.callgraph.analyze(gpa, cart.rom, umap.bytes, seeds.items);
        defer g.deinit();

        // Ranked by complexity: the routines whose bodies branch the most are
        // where the frame goes and where a verbatim copy is hardest to prove.
        const by_cx = try gpa.dupe(core.callgraph.Node, g.nodes);
        defer gpa.free(by_cx);
        std.mem.sort(core.callgraph.Node, by_cx, {}, struct {
            pub fn lt(_: void, x: core.callgraph.Node, y: core.callgraph.Node) bool {
                return x.complexity() > y.complexity();
            }
        }.lt);
        try out.print("\n  call graph: {d} routine(s), {d} edge(s), {d} unresolved dispatch site(s)\n", .{ g.nodes.len, g.edges.len, g.unresolved });
        try out.print("    entry     bytes  cx  callers  calls  indirect\n", .{});
        var shown: usize = 0;
        for (by_cx) |n| {
            if (n.instrs == 0) continue;
            if (shown == 16) break;
            shown += 1;
            try out.print("    ${x:0>6}  {d:>6}  {d:>3}  {d:>7}  {d:>5}  {d:>8}\n", .{ n.entry, n.bytes, n.complexity(), n.callers, n.calls_out, n.indirect });
        }
        // Every routine, tab-separated, for whatever wants to sort it.
        var tsv: std.array_list.Managed(u8) = .init(gpa);
        defer tsv.deinit();
        try tsv.appendSlice("entry\tbytes\tinstrs\tcomplexity\tcallers\tcalls_out\tindirect\n");
        for (g.nodes) |n| {
            if (n.instrs == 0) continue;
            const line = try std.fmt.allocPrint(gpa, "{x:0>6}\t{d}\t{d}\t{d}\t{d}\t{d}\t{d}\n", .{
                n.entry, n.bytes, n.instrs, n.complexity(), n.callers, n.calls_out, n.indirect,
            });
            defer gpa.free(line);
            try tsv.appendSlice(line);
        }
        std.Io.Dir.cwd().writeFile(io, .{ .sub_path = path, .data = tsv.items }) catch {
            try out.print("error: cannot write '{s}'\n", .{path});
            try out.flush();
            std.process.exit(1);
        };
        try out.print("  wrote {s}\n", .{path});
        try out.flush();
    }

    if (args.usage_map_out) |path| {
        writeUsageMap(io, path, umap.bytes, con.cart.chip) catch {
            try out.print("error: cannot write '{s}'\n", .{path});
            try out.flush();
            std.process.exit(1);
        };
        const extra: usize = switch (con.cart.chip) {
            .sa1 => 1 << 24,
            .superfx => 1 << 23,
            else => 0,
        };
        try out.print(
            "wrote {s} ({d:.1} MiB — S-CPU block recorded, SMP{s} zero-filled; " ++
                "bsnes-plus -usage.bin layout, DiztinGUIsh-importable)\n",
            .{
                path,
                @as(f64, @floatFromInt(core.usage_map.cpu_map_len + core.usage_map.smp_map_len + extra)) / (1024 * 1024),
                switch (con.cart.chip) {
                    .sa1 => " and SA-1 blocks",
                    .superfx => " and Super FX blocks",
                    else => " block",
                },
            },
        );
    }

    if (args.bottleneck_report) {
        try writeBottleneckReport(gpa, json_out, args, con, mov, samples.items, .{
            .initial_frame = initial_frame,
            .initial_master_clock = initial_clock,
            .initial_scanline = initial_scanline,
            .initial_state_sha256 = initial_state_sha256,
            .pre_intervention_state_sha256 = pre_intervention_state_sha256,
            .initial_cpu_divisor = initial_cpu_divisor,
            .sample_limit = want,
            .frames_run = frames_run,
            .movie_entries_consumed = if (mov) |m| @min(feed.cursor, m.frames.len) else 0,
            .movie_input_complete = mov != null and feed.done(),
            .movie_tail_complete = if (movie_end) |end| frames_run >= end else false,
        }, if (work_probe_config) |*config| config else null, if (candidate_config) |*config| config else null);
        return;
    }

    const scratch = try gpa.alloc(f64, samples.items.len);
    const sum = profile.summarise(samples.items, scratch);

    const h = &con.cart.header;
    const chip = @tagName(con.cart.chip);
    const map = @tagName(h.mapping);
    const title = std.mem.trim(u8, &h.title, " \x00");

    if (args.json) {
        try out.print(
            // `std.json.fmt` emits the surrounding quotes itself.
            "{{\"rom\":{f},\"title\":{f},\"map\":\"{s}\",\"chip\":\"{s}\"," ++
                "\"fastrom\":{},\"frames\":{}," ++
                "\"slow_frames\":{},\"slow_ratio\":{d:.4}," ++
                "\"stall_frames\":{},\"stalls\":{}," ++
                "\"longest_stall\":{},\"longest_stall_at\":{}," ++
                "\"mean_util\":{d:.4},\"median_util\":{d:.4},\"p95_util\":{d:.4}," ++
                "\"max_util\":{d:.4},\"verdict\":\"{s}\"",
            .{
                std.json.fmt(args.rom, .{}), std.json.fmt(title, .{}),
                map,                         chip,
                h.fastRom(),                 sum.frames,
                sum.slow_frames,             sum.slowRatio(),
                sum.stall_frames,            sum.stalls,
                sum.longest_stall,           sum.longest_stall_at,
                sum.mean_util,               sum.median_util,
                sum.p95_util,                sum.max_util,
                @tagName(sum.verdict),
            },
        );
        {
            const c = profile.assessConversion(&con.prof, sum.verdict);
            try out.print(
                ",\"conversion\":{{\"warranted\":{},\"concentrated\":{},\"covered\":{d:.4}," ++
                    "\"slow_work\":{},\"main_share\":{d:.4},\"wram_min\":{},\"wram_max\":{}," ++
                    "\"wram_exact\":{},\"pages\":{},\"fits_iram\":{},\"fits_bwram\":{}," ++
                    "\"shared_pages\":{},\"mmio\":{},\"wram_dma\":{},\"entries\":[",
                .{
                    c.warranted,      c.concentrated, c.covered,
                    c.slow_work,      c.main_share,   c.wram.min_bytes,
                    c.wram.max_bytes, c.wram.exact,   c.pages,
                    c.fits_iram,      c.fits_bwram,   c.shared_pages,
                    c.mmio_regs,      c.wram_dma,
                },
            );
            for (c.entries[0..c.n], 0..) |e, i| {
                if (i != 0) try out.print(",", .{});
                try out.print("\"{x:0>2}:{x:0>4}\"", .{ e >> 16, e & 0xFFFF });
            }
            try out.print("]}}", .{});
            if (args.plan) {
                const plan = profile.planRelocation(&con.prof, c);
                try out.print(",\"plan\":{{\"viable\":{},\"iram_used\":{},\"bwram_used\":{}," ++
                    "\"has_dp\":{},\"overflow\":{},\"regions\":[", .{
                    plan.viable, plan.iram_used,       plan.bwram_used,
                    plan.has_dp, plan.region_overflow,
                });
                for (plan.regions[0..plan.n], 0..) |r, ri| {
                    if (ri != 0) try out.print(",", .{});
                    try out.print(
                        "{{\"start\":{},\"len\":{},\"exact\":{},\"heat\":{},\"dest\":\"{s}\"," ++
                            "\"dest_off\":{},\"dp\":{},\"shared\":{},\"dma_fed\":{}}}",
                        .{
                            r.start, r.len,            r.exact,
                            r.heat,  @tagName(r.dest), r.dest_off,
                            r.dp,    r.shared_outside, r.dma_fed,
                        },
                    );
                }
                try out.print("]}}", .{});
            }
        }
        if (args.routines) {
            const rows = try routineRows(gpa, &con.prof);
            const total = attributedTotal(rows);
            const verdict = wramVerdict(topCodeRows(rows));
            try out.print(",\"stack_resets\":{},\"routines_dropped\":{},\"wram_verdict\":" ++
                "{{\"bytes\":{},\"pages\":{},\"fits_iram\":{},\"fits_bwram\":{}}},\"main_dma\":[", .{
                con.prof.stack_resets, con.prof.routines_dropped,
                verdict.union_bytes,   verdict.union_pages,
                verdict.fits_iram,     verdict.fits_bwram,
            });
            for (con.prof.main_dma[0..con.prof.n_main_dma], 0..) |d, di| {
                if (di != 0) try out.print(",", .{});
                try printDmaUseJson(out, d);
            }
            try out.print("],\"routines\":[", .{});
            for (rows, 0..) |r, i| {
                if (i != 0) try out.print(",", .{});
                switch (r.what) {
                    .waiting => try out.print("{{\"entry\":\"(waiting)\"", .{}),
                    .main => try out.print("{{\"entry\":\"(main)\"", .{}),
                    .code => {
                        try out.print("{{\"entry\":\"{x:0>2}:{x:0>4}\",\"kind\":\"{s}\",\"calls\":{},\"incl\":{}", .{
                            r.entry >> 16, r.entry & 0xFFFF, @tagName(r.kind), r.calls, r.incl,
                        });
                        try out.print(
                            ",\"wram_min\":{},\"wram_max\":{},\"wram_exact\":{},\"touches_sram\":{},\"shared\":{},\"mmio\":[",
                            .{ r.wram.min_bytes, r.wram.max_bytes, r.wram.exact, r.touches_sram, wramShared(rows, i) },
                        );
                        for (r.mmio_regs, 0..) |reg, mi| {
                            if (mi != 0) try out.print(",", .{});
                            try out.print("\"${x:0>4}\"", .{reg});
                        }
                        try out.print("],\"dma\":[", .{});
                        for (r.dma, 0..) |d, di| {
                            if (di != 0) try out.print(",", .{});
                            try printDmaUseJson(out, d);
                        }
                        try out.print("]", .{});
                    },
                }
                try out.print(",\"self\":{},\"self_pct\":{d:.4},\"slow\":{}}}", .{
                    r.self, pct(r.self, total), r.slow,
                });
            }
            try out.print("]", .{});
        }
        try out.print("}}\n", .{});
        try out.flush();
        return;
    }

    const seconds = @as(f64, @floatFromInt(sum.frames)) / 60.0;
    try out.print("{s}\n", .{title});
    try out.print("  {s}, {s}, {s}\n", .{
        map,
        if (con.cart.chip == .none) "no coprocessor" else chip,
        if (h.fastRom()) "FastROM" else "SlowROM",
    });
    try out.print("  profiled {} frames ({d:.0}s) after {} boot frames\n\n", .{
        sum.frames, seconds, args.skip,
    });

    try out.print("  CPU utilisation   mean {d:.0}%   median {d:.0}%   p95 {d:.0}%   max {d:.0}%\n", .{
        sum.mean_util * 100, sum.median_util * 100, sum.p95_util * 100, sum.max_util * 100,
    });
    try out.print("  slowdown          {} of {} frames ({d:.1}%)\n", .{
        sum.slow_frames, sum.frames, sum.slowRatio() * 100,
    });
    if (sum.n_slow_runs > 0) {
        try out.print("    at frame(s):", .{});
        for (sum.slow_runs[0..sum.n_slow_runs]) |r| try out.print(" {}(x{})", .{ r.start, r.len });
        try out.print("\n", .{});
    }
    if (sum.stalls > 0) {
        try out.print("  stalls            {} ({} frames) — loads or transitions, not slowdown\n", .{
            sum.stalls, sum.stall_frames,
        });
        try out.print("  longest           {} frames, from frame {}\n", .{
            sum.longest_stall, sum.longest_stall_at,
        });
    }

    try printOffloadCensus(out, samples.items, &con.prof.census, &con.prof);

    try out.print("\n  verdict: {s}\n", .{sum.verdict.describe()});
    switch (sum.verdict) {
        .not_cpu_bound => try out.print(
            \\    The CPU idles through {d:.0}% of an average frame and never falls behind.
            \\    A faster CPU has nothing to do here.
            \\
        , .{(1 - sum.mean_util) * 100}),
        .at_the_limit => try out.print(
            \\    Never falls behind, but its 95th-percentile frame is {d:.0}% busy: there is
            \\    nothing left over. Not slow today; the first thing that would break if
            \\    anything were added to it.
            \\
        , .{sum.p95_util * 100}),
        .drops_frames => try out.print(
            \\    Loses {d:.1}% of its frames to slowdown — occasional, not constant.
            \\    Worth finding out where before drawing any conclusion.
            \\
        , .{sum.slowRatio() * 100}),
        .saturated => try out.print(
            \\    Its MEDIAN frame is {d:.0}% busy, yet it loses only {d:.1}% of its frames to
            \\    slowdown: this game is not trying to hit 60. It renders on its own slower
            \\    schedule, so it cannot miss a deadline it never set — which is why a
            \\    dropped-frame count understates it. A faster CPU would not remove
            \\    slowdown here; it would raise the frame rate.
            \\
        , .{ sum.median_util * 100, sum.slowRatio() * 100 }),
        .cpu_bound => try out.print(
            \\    Loses {d:.1}% of its frames to slowdown, spread through the capture rather
            \\    than bunched into loads. This is a game genuinely short of CPU, and the
            \\    kind a conversion exists for.
            \\
        , .{sum.slowRatio() * 100}),
        .no_signal => try out.print(
            \\    The game never read the controller — not in one of {} frames. It has not
            \\    finished booting, or it is sitting on something that does not poll, or it
            \\    has hung. Every frame looks dropped and none of them mean anything, so
            \\    there is no verdict to give. Try a longer --skip.
            \\
        , .{sum.frames}),
    }

    const conv = profile.assessConversion(&con.prof, sum.verdict);
    try printConversion(out, conv);
    if (args.plan) try printPlan(out, profile.planRelocation(&con.prof, conv));

    if (args.hot) {
        // Where every cycle went, loop or not.
        const Page = struct { pc: u32, cycles: u64 };
        var pages: std.array_list.Managed(Page) = .init(gpa);
        for (con.prof.pages, 0..) |c, i| {
            if (c != 0) try pages.append(.{ .pc = @intCast(i << 8), .cycles = c });
        }
        std.mem.sort(Page, pages.items, {}, struct {
            pub fn gt(_: void, a: Page, b: Page) bool {
                return a.cycles > b.cycles;
            }
        }.gt);
        var total: u64 = 0;
        for (pages.items) |e| total += e.cycles;
        try out.print("\n  hottest 256-byte pages ({} distinct, {} cycles total)\n", .{ pages.items.len, total });
        for (pages.items[0..@min(12, pages.items.len)]) |e| {
            try out.print("     ${x:0>6}   {d:>14}  {d:>5.1}%\n", .{
                e.pc, e.cycles, @as(f64, @floatFromInt(e.cycles)) * 100 / @as(f64, @floatFromInt(total)),
            });
        }

        var hot: [profile.hot_slots]profile.Hot = con.prof.hot;
        std.mem.sort(profile.Hot, &hot, {}, struct {
            pub fn gt(_: void, a: profile.Hot, b: profile.Hot) bool {
                return a.cycles > b.cycles;
            }
        }.gt);
        try out.print("\n  hottest loops (>= {} revisits)\n", .{profile.min_iters});
        try out.print("     {s:<10} {s:>14} {s:>13} {s:>10}  {s}\n", .{ "pc", "cycles", "instructions", "entries", "counted as" });
        for (hot[0..@min(12, hot.len)]) |e| {
            if (e.pc == profile.Hot.empty or e.cycles == 0) break;
            try out.print("     ${x:0>6}   {d:>14} {d:>13} {d:>10}  {s}\n", .{
                e.pc, e.cycles, e.iters, e.hits, if (e.idle) "idle" else "WORK",
            });
        }
    }

    if (args.routines) {
        // Step two: where the frame goes, routine by routine. "(waiting)" is
        // every cycle the wait classifier called idle — kept out of the code
        // rows so the ranking shows work, which is what a conversion moves.
        // "(main)" is code running under no call frame at all.
        const rows = try routineRows(gpa, &con.prof);
        const total = attributedTotal(rows);
        var shown: usize = 0;
        for (rows) |r| shown += @intFromBool(r.what == .code);
        try out.print("\n  routines ({} named; showing the top {} by self time)\n", .{
            shown, @min(rows.len, routine_rows_shown),
        });
        try out.print("     {s:<10} {s:>9} {s:>14} {s:>7} {s:>7} {s:>7}  {s}\n", .{
            "entry", "calls", "self cycles", "self%", "incl%", "slow%", "",
        });
        for (rows[0..@min(rows.len, routine_rows_shown)], 0..) |r, i| {
            switch (r.what) {
                .waiting => try out.print("     {s:<10} {s:>9} {d:>14} {d:>6.1}% {s:>7} {d:>6.1}%\n", .{
                    "(waiting)", "-", r.self, pct(r.self, total), "-", pct(r.slow, r.self),
                }),
                .main => {
                    try out.print("     {s:<10} {s:>9} {d:>14} {d:>6.1}% {s:>7} {d:>6.1}%\n", .{
                        "(main)", "-", r.self, pct(r.self, total), "-", pct(r.slow, r.self),
                    });
                    for (con.prof.main_dma[0..con.prof.n_main_dma]) |d| {
                        try out.print("                dma  ", .{});
                        try printDmaUse(out, d);
                        try out.print("\n", .{});
                    }
                },
                .code => {
                    try out.print("     ${x:0>2}:{x:0>4}   {d:>9} {d:>14} {d:>6.1}% {d:>6.1}% {d:>6.1}%  {s}\n", .{
                        r.entry >> 16,       r.entry & 0xFFFF,
                        r.calls,             r.self,
                        pct(r.self, total),  pct(r.incl, total),
                        pct(r.slow, r.self), if (r.kind == .code) "" else @tagName(r.kind),
                    });
                    // Step three: what it would cost to move — its WRAM
                    // footprint (must relocate), MMIO it cannot reach from
                    // the SA-1, and whether another top routine shares its
                    // WRAM (moving one would strand the other).
                    try out.print("                wram ", .{});
                    try printWramFootprint(out, r.wram);
                    if (r.touches_sram) try out.print("  bw-ram/sram", .{});
                    if (wramShared(rows, i)) try out.print("  SHARED", .{});
                    if (r.mmio_regs.len > 0) {
                        try out.print("  mmio", .{});
                        for (r.mmio_regs, 0..) |reg, mi| {
                            if (mi == 6) {
                                try out.print(" +{} more", .{r.mmio_regs.len - mi});
                                break;
                            }
                            try out.print(" ${x:0>4}", .{reg});
                        }
                    }
                    try out.print("\n", .{});
                    // The DMA it arms: a WRAM-sourced transfer is a blocker —
                    // relocate the state and the transfer ships garbage
                    // unless it is re-sourced or proxied.
                    for (r.dma) |d| {
                        try out.print("                dma  ", .{});
                        try printDmaUse(out, d);
                        try out.print("\n", .{});
                    }
                    if (r.dma_overflow)
                        try out.print("                dma  (more channel uses than the {} tracked)\n", .{profile.dma_use_cap});
                },
            }
        }
        if (con.prof.stack_resets != 0 or con.prof.routines_dropped != 0) {
            try out.print("     ({} stack resets; {} cycles in dropped routines)\n", .{
                con.prof.stack_resets, con.prof.routines_dropped,
            });
        }
        if (!con.prof.attributionBalanced()) {
            try out.print("     WARNING: attribution imbalance — the table does not sum to work+idle (bug)\n", .{});
        }

        const verdict = wramVerdict(topCodeRows(rows));
        try out.print("\n  WRAM working set of the top routines: ", .{});
        if (verdict.union_pages == 0) {
            try out.print("none recorded (no WRAM access seen in the top routines)\n", .{});
        } else {
            try printByteCount(out, verdict.union_bytes);
            try out.print(" across {} page(s) of {} — ", .{ verdict.union_pages, profile.wram_page_count });
            if (verdict.fits_iram) {
                try out.print("fits I-RAM (2 KiB): a conversion has somewhere to put it.\n", .{});
            } else if (verdict.fits_bwram) {
                try out.print("too big for I-RAM (2 KiB) but fits cartridge BW-RAM (256 KiB).\n", .{});
            } else {
                try out.print("exceeds even BW-RAM (256 KiB) — would not fit as a straight port.\n", .{});
            }
            try out.print(
                \\    (page-granularity upper bound: a touched 256-byte page counts as fully
                \\    used even if only one byte of it is. SHARED above names the blocker —
                \\    moving that routine strands whichever other one shares its page.)
                \\
            , .{});
        }
    }

    // Everything a reader could over-trust, said out loud. What drove the run
    // is the first thing a reader needs, because every number below is a
    // number *about that run* — a demo loop, a chosen moment, and a recorded
    // playthrough are three different games as far as the frame budget cares.
    if (args.n_movies != 0) {
        try out.print(
            \\
            \\  Replayed {s} — real recorded input, so this is gameplay rather than a demo.
            \\
        , .{args.movies[0]});
    } else {
        try out.print(
            \\
            \\  Measured from the game's own attract/demo loop — no buttons were pressed.
            \\
        , .{});
    }
    try out.print(
        \\  Idle is WAI plus loops that change nothing, so a wait this misses reads as
        \\  work: utilisation is an UPPER bound. A game that polls the pad in its NMI
        \\  handler never registers a dropped frame at all, so slowdown is a LOWER
        \\  bound. The two errors bracket the truth; they do not compound.
        \\
    , .{});
    try out.flush();
}

pub var routine_rows_shown: usize = 16;

/// Write a usage map in bsnes-plus's `-usage.bin` layout: the CPU block
/// verbatim, then a zero-filled SMP block, then a zero-filled coprocessor
/// block when the cart carries one (SA-1: 16 MiB, Super FX: 8 MiB) — so the
/// byte layout matches what bsnes-plus writes for the same cart and existing
/// importers need no special-casing.
pub fn writeUsageMap(io: std.Io, path: []const u8, cpu: []const u8, chip: core.cartridge.ChipKind) !void {
    var file = try std.Io.Dir.cwd().createFile(io, path, .{});
    defer file.close(io);
    var buf: [4096]u8 = undefined;
    var fw = file.writer(io, &buf);
    const wr = &fw.interface;

    try wr.writeAll(cpu);
    const zeros: [4096]u8 = @splat(0);
    var left: usize = core.usage_map.smp_map_len + @as(usize, switch (chip) {
        .sa1 => 1 << 24,
        .superfx => 1 << 23,
        else => 0,
    });
    while (left != 0) {
        const n = @min(left, zeros.len);
        try wr.writeAll(zeros[0..n]);
        left -= n;
    }
    try wr.flush();
}

test "usage-map file layout: block sizes per chip, CPU bytes verbatim" {
    const io = std.testing.io;
    const gpa = std.testing.allocator;

    const root = ".usage-map-test-tmp";
    std.Io.Dir.cwd().deleteTree(io, root) catch {};
    try std.Io.Dir.cwd().createDirPath(io, root);
    defer std.Io.Dir.cwd().deleteTree(io, root) catch {};

    const cpu = try gpa.alloc(u8, core.usage_map.cpu_map_len);
    defer gpa.free(cpu);
    @memset(cpu, 0);
    cpu[0x00_8000] = core.usage_map.flag_opcode | core.usage_map.flag_exec;
    cpu[0xFF_FFFF] = core.usage_map.flag_read;

    // A plain cart: CPU + SMP blocks only.
    try writeUsageMap(io, root ++ "/plain-usage.bin", cpu, .none);
    const plain = try std.Io.Dir.cwd().readFileAlloc(io, root ++ "/plain-usage.bin", gpa, .limited(64 << 20));
    defer gpa.free(plain);
    try std.testing.expectEqual(core.usage_map.cpu_map_len + core.usage_map.smp_map_len, plain.len);
    try std.testing.expectEqual(cpu[0x00_8000], plain[0x00_8000]);
    try std.testing.expectEqual(cpu[0xFF_FFFF], plain[0xFF_FFFF]);
    try std.testing.expectEqual(@as(u8, 0), plain[core.usage_map.cpu_map_len]); // SMP zeros

    // A Super FX cart appends its (zero) 8 MiB block.
    try writeUsageMap(io, root ++ "/sfx-usage.bin", cpu, .superfx);
    const st = try std.Io.Dir.cwd().statFile(io, root ++ "/sfx-usage.bin", .{});
    try std.testing.expectEqual(
        @as(u64, core.usage_map.cpu_map_len + core.usage_map.smp_map_len + (1 << 23)),
        st.size,
    );
}

/// Stage S2: the relocation plan — where each region of the hot set's WRAM
/// state lands on the SA-1 side, and what each move costs.
pub fn printPlan(out: *std.Io.Writer, plan: core.profile.Plan) !void {
    if (!plan.viable) {
        try out.print("\n  relocation plan: none — the conversion verdict above gave the planner no hot set.\n", .{});
        return;
    }
    var total_heat: u64 = 0;
    for (plan.regions[0..plan.n]) |r| total_heat += r.heat;

    try out.print("\n  relocation plan (stage S2): {} region(s), I-RAM {}/{} bytes, BW-RAM ", .{
        plan.n, plan.iram_used, core.profile.iram_bytes,
    });
    try printByteCount(out, plan.bwram_used);
    if (plan.has_dp) try out.print("; SA-1 boots with D=$3000 (dp window in I-RAM)", .{});
    try out.print("\n", .{});
    try out.print("     {s:<16} {s:>6}  {s:<16} {s:>5}  {s}\n", .{ "wram", "size", "dest", "heat", "" });
    for (plan.regions[0..plan.n]) |r| {
        const bank: u32 = 0x7E + (r.start >> 16);
        const lo: u32 = r.start & 0xFFFF;
        var range_buf: [16]u8 = undefined;
        const range = if (r.len == 1)
            std.fmt.bufPrint(&range_buf, "${x:0>2}:{x:0>4}", .{ bank, lo }) catch ""
        else
            std.fmt.bufPrint(&range_buf, "${x:0>2}:{x:0>4}-{x:0>4}", .{ bank, lo, (r.start + r.len - 1) & 0xFFFF }) catch "";
        var dest_buf: [16]u8 = undefined;
        const dest = switch (r.dest) {
            .iram => std.fmt.bufPrint(&dest_buf, "I-RAM ${x:0>4}", .{0x3000 + r.dest_off}) catch "",
            .bwram => std.fmt.bufPrint(&dest_buf, "BW-RAM ${x:0>2}:{x:0>4}", .{ 0x40 + (r.dest_off >> 16), r.dest_off & 0xFFFF }) catch "",
        };
        try out.print("     {s:<16} {d:>6}  {s:<16} {d:>4.0}%  {s}{s}{s}{s}\n", .{
            range,
            r.len,
            dest,
            pct(r.heat, total_heat),
            if (r.dp) "dp " else "",
            if (r.dma_fed) "feeds-DMA " else "",
            if (r.shared_outside) "SHARED " else "",
            if (r.exact) "" else "page-bound",
        });
    }
    if (plan.region_overflow)
        try out.print("     (more regions than the {} tracked — this plan is a prefix)\n", .{core.profile.plan_region_cap});
    try out.print(
        \\    (heat is each region's share of the hot set's slow-frame work. A page-bound
        \\    row is an upper bound: the whole touched page moves. SHARED rows need the
        \\    resident side re-pointed too — I-RAM and BW-RAM are visible to both CPUs,
        \\    so sharing is rewrite work, not a refusal. feeds-DMA rows sit in BW-RAM
        \\    because a transfer's A-bus side needs a linear address.)
        \\
    , .{});
}

/// The unified `conversion:` paragraph — the report's bottom line, tying the
/// slow-frame concentration to the WRAM fit and the blockers. Graded: not
/// warranted / worth attempting (with any blockers each on their own line) /
/// warranted but diffuse.
pub fn printConversion(out: *std.Io.Writer, c: core.profile.Conversion) !void {
    if (!c.warranted) {
        try out.print("\n  conversion: not warranted — the game is not short of CPU (see the verdict above).\n", .{});
        return;
    }
    if (c.slow_work == 0 or c.n == 0) {
        try out.print(
            \\
            \\  conversion: warranted, but no slow-frame work was attributed to any routine
            \\  (all of it ran while waiting, or the capture was too short). Nothing to rank.
            \\
        , .{});
        return;
    }
    if (!c.concentrated) {
        try out.print(
            \\
            \\  conversion: warranted but diffuse — the top {} routine(s) cover only {d:.0}% of
            \\  the work in dropped frames
        , .{ c.n, c.covered * 100 });
        if (c.main_share >= 0.10) try out.print(
            \\, and {d:.0}% of it runs at the top level, under no
            \\  call frame
        , .{c.main_share * 100});
        try out.print(
            \\. There is no small set to move; this is a restructuring, not a
            \\  relocation.
            \\
        , .{});
        return;
    }

    try out.print("\n  conversion: {d:.0}% of the work in dropped frames lands in {} routine(s) (", .{
        c.covered * 100, c.n,
    });
    for (c.entries[0..c.n], 0..) |e, i| {
        if (i != 0) try out.print(", ", .{});
        try out.print("${x:0>2}:{x:0>4}", .{ e >> 16, e & 0xFFFF });
    }
    try out.print(")\n  whose combined WRAM working set is ", .{});
    if (c.pages == 0) {
        try out.print("empty (no WRAM access recorded)", .{});
    } else {
        try printWramFootprint(out, c.wram);
        try out.print(" across {} page(s)", .{c.pages});
    }
    if (c.fits_iram) {
        try out.print(" — fits I-RAM (2 KiB).\n", .{});
    } else if (c.fits_bwram) {
        try out.print(" — too big for I-RAM (2 KiB) but fits\n  cartridge BW-RAM (256 KiB).\n", .{});
    } else {
        try out.print(" — exceeds even BW-RAM (256 KiB); a straight\n  port cannot hold it.\n", .{});
    }

    var blockers = false;
    if (c.shared_pages != 0) {
        blockers = true;
        try out.print(
            "  BUT: {} WRAM page(s) of that set are shared with code that stays behind —\n" ++
                "  moving the set strands state both sides touch.\n",
            .{c.shared_pages},
        );
    }
    if (c.wram_dma) {
        blockers = true;
        try out.print(
            "  BUT: a DMA/HDMA the set arms is WRAM-sourced — relocate the state and the\n" ++
                "  transfer must be re-sourced or proxied.\n",
            .{},
        );
    }
    if (c.mmio_regs != 0) {
        try out.print("  It reaches {}{s} MMIO register(s) the SA-1 cannot touch — each access needs\n  an S-CPU stub.\n", .{
            c.mmio_regs, if (c.mmio_overflow) "+" else "",
        });
    }
    if (!c.fits_bwram) {
        try out.print("  Not worth attempting as a relocation at this size.\n", .{});
    } else if (blockers) {
        try out.print("  Worth attempting only with the blockers above priced in.\n", .{});
    } else {
        try out.print("  No page of it is shared with resident code and no DMA sources it. Worth\n  attempting.\n", .{});
    }
}

/// One DMA use as the routine table's detail line shows it, e.g.
/// `gdma ch1 $7E:2000 -> $2118 (4.0 KiB, 214 arms) WRAM` — the arrow shows
/// which side the A-bus address is; the WRAM tag is the blocker call-out.
pub fn printDmaUse(out: *std.Io.Writer, d: core.profile.DmaUse) !void {
    switch (d.kind) {
        .gdma => {
            try out.print("gdma ch{d} ${x:0>2}:{x:0>4} {s} $21{x:0>2} (", .{
                d.channel,                       d.src >> 16, d.src & 0xFFFF,
                if (d.a_is_dest) "<-" else "->", d.b_reg,
            });
            try printByteCount(out, d.bytes_max);
            try out.print(", {d} arm(s))", .{d.arms});
            if (d.src_wram) try out.print("  WRAM", .{});
        },
        .hdma => {
            try out.print("hdma ch{d} table ${x:0>2}:{x:0>4} -> $21{x:0>2} ({d} arm(s))", .{
                d.channel, d.src >> 16, d.src & 0xFFFF, d.b_reg, d.arms,
            });
            if (d.src_wram) try out.print("  WRAM TABLE", .{});
            if (d.indirect_wram) try out.print("  WRAM INDIRECT", .{});
        },
    }
}

/// The same use as a JSON object (no trailing separator).
pub fn printDmaUseJson(out: *std.Io.Writer, d: core.profile.DmaUse) !void {
    try out.print(
        "{{\"kind\":\"{s}\",\"ch\":{d},\"src\":\"{x:0>2}:{x:0>4}\",\"b_reg\":\"$21{x:0>2}\"," ++
            "\"bytes\":{d},\"a_is_dest\":{},\"arms\":{d},\"src_wram\":{},\"indirect_wram\":{}}}",
        .{
            @tagName(d.kind), d.channel, d.src >> 16,
            d.src & 0xFFFF,   d.b_reg,   d.bytes_max,
            d.a_is_dest,      d.arms,    d.src_wram,
            d.indirect_wram,
        },
    );
}

/// One row of the `--routines` table: a named routine, or one of the two
/// synthetic rows the attribution invariant needs — "(waiting)" (idle cycles,
/// wherever the wait lived) and "(main)" (code under no call frame).
pub const RoutineRow = struct {
    what: enum { code, waiting, main },
    entry: u24 = 0,
    kind: core.profile.RoutineKind = .code,
    calls: u64 = 0,
    self: u64,
    incl: u64 = 0,
    slow: u64,
    /// Step three, `.code` rows only: what its data accesses were made of.
    wram: core.profile.WramFootprint = .{ .min_bytes = 0, .max_bytes = 0, .exact = true },
    wram_pages: core.profile.WramPages = @splat(0),
    /// Slices into the profiler's own `Routine` — valid as long as `prof`
    /// (i.e. `con.prof`) outlives the report, which it does.
    mmio_regs: []const u16 = &.{},
    touches_sram: bool = false,
    /// DMA/HDMA channels this routine armed (same lifetime note).
    dma: []const core.profile.DmaUse = &.{},
    dma_overflow: bool = false,
};

/// Collect and rank every routine with self time, synthetics included.
pub fn routineRows(gpa: std.mem.Allocator, prof: *const core.profile.Profiler) ![]RoutineRow {
    var rows: std.array_list.Managed(RoutineRow) = .init(gpa);
    if (prof.waiting_self != 0)
        try rows.append(.{ .what = .waiting, .self = prof.waiting_self, .slow = prof.waiting_slow });
    if (prof.main_self != 0)
        try rows.append(.{ .what = .main, .self = prof.main_self, .slow = prof.main_slow });
    for (prof.routines, 0..) |r, i| {
        if (r.entry == core.profile.Routine.empty or r.self_cycles == 0) continue;
        try rows.append(.{
            .what = .code,
            .entry = @intCast(r.entry),
            .kind = r.kind,
            .calls = r.calls,
            .self = r.self_cycles,
            .incl = r.incl_cycles,
            .slow = r.slow_cycles,
            .wram = r.wramFootprint(),
            .wram_pages = r.wram_pages,
            .mmio_regs = prof.routines[i].mmio_regs[0..r.n_mmio_regs],
            .touches_sram = r.touches_sram,
            .dma = prof.routines[i].dma[0..r.n_dma],
            .dma_overflow = r.dma_overflow,
        });
    }
    std.mem.sort(RoutineRow, rows.items, {}, struct {
        pub fn gt(_: void, a: RoutineRow, b: RoutineRow) bool {
            return a.self > b.self;
        }
    }.gt);
    return rows.items;
}

test "routine rows carry the WRAM footprint and shared flag into the report" {
    var p: core.profile.Profiler = .init;
    const cyc: u64 = 6;
    // main -> A: touches $7E:1000.
    p.step(0x00_9000, cyc, false, null, null, .{ .kind = .call, .target = 0x00_A000, .sp_before = 0x1FF, .sp_after = 0x1FD });
    p.step(0x00_A000, cyc, false, 0x7E_1000, null, .{});
    p.step(0x00_A003, cyc, false, null, null, .{ .kind = .ret, .target = 0, .sp_before = 0x1FD, .sp_after = 0x1FF });
    // main -> B: touches $7E:1005 (same 256-byte page as A) and MMIO $4212,
    // and arms a WRAM-sourced GDMA while on top.
    p.step(0x00_9006, cyc, false, null, null, .{ .kind = .call, .target = 0x00_B000, .sp_before = 0x1FF, .sp_after = 0x1FD });
    p.step(0x00_B000, cyc, false, 0x7E_1005, null, .{});
    p.step(0x00_B003, cyc, false, 0x00_4212, null, .{});
    p.noteDmaArm(.gdma, 1, 0x7E_2000, 0x400, 0x18, false, null);
    p.step(0x00_B006, cyc, false, null, null, .{ .kind = .ret, .target = 0, .sp_before = 0x1FD, .sp_after = 0x1FF });

    var arena_state = std.heap.ArenaAllocator.init(std.testing.allocator);
    defer arena_state.deinit();
    const rows = try routineRows(arena_state.allocator(), &p);

    var a_idx: ?usize = null;
    var b_idx: ?usize = null;
    for (rows, 0..) |r, i| {
        if (r.what != .code) continue;
        if (r.entry == 0x00_A000) a_idx = i;
        if (r.entry == 0x00_B000) b_idx = i;
    }
    const a = rows[a_idx.?];
    const b = rows[b_idx.?];

    try std.testing.expect(a.wram.exact);
    try std.testing.expectEqual(@as(u32, 1), a.wram.min_bytes);
    try std.testing.expect(b.wram.exact);
    try std.testing.expectEqual(@as(u32, 1), b.wram.min_bytes);
    try std.testing.expectEqual(@as(usize, 1), b.mmio_regs.len);
    try std.testing.expectEqual(@as(u16, 0x4212), b.mmio_regs[0]);
    try std.testing.expect(!b.touches_sram);
    try std.testing.expectEqual(@as(usize, 1), b.dma.len);
    try std.testing.expect(b.dma[0].src_wram);
    try std.testing.expectEqual(@as(usize, 0), a.dma.len);

    // Same 256-byte page ($7E1000 and $7E1005): each names the other.
    try std.testing.expect(wramShared(rows, a_idx.?));
    try std.testing.expect(wramShared(rows, b_idx.?));

    const verdict = wramVerdict(topCodeRows(rows));
    try std.testing.expectEqual(@as(u32, 1), verdict.union_pages);
    try std.testing.expectEqual(@as(u32, 256), verdict.union_bytes);
    try std.testing.expect(verdict.fits_iram);
    try std.testing.expect(verdict.fits_bwram);
}

/// Sum of every row's self time == everything banked as work or idle: the
/// denominator every percentage in the table is against.
pub fn attributedTotal(rows: []const RoutineRow) u64 {
    var t: u64 = 0;
    for (rows) |r| t += r.self;
    return t;
}

pub fn pct(part: u64, whole: u64) f64 {
    if (whole == 0) return 0;
    return @as(f64, @floatFromInt(part)) * 100 / @as(f64, @floatFromInt(whole));
}

/// The `.code` rows the WRAM verdict and the report table agree on: the same
/// top `routine_rows_shown` by self time that the table prints.
pub fn topCodeRows(rows: []const RoutineRow) []const RoutineRow {
    return rows[0..@min(rows.len, routine_rows_shown)];
}

/// Does `rows[idx]` share a WRAM page with any *other* named routine in
/// `rows`? Moving one of them to the SA-1 would strand the other's state on
/// the wrong side of the bus. Checked against the full set, not just what is
/// displayed — a routine ranked outside the shown table can still be the
/// thing a displayed routine's WRAM is shared with.
pub fn wramShared(rows: []const RoutineRow, idx: usize) bool {
    if (rows[idx].what != .code) return false;
    for (rows, 0..) |other, j| {
        if (j == idx or other.what != .code) continue;
        if (core.profile.pagesOverlap(rows[idx].wram_pages, other.wram_pages)) return true;
    }
    return false;
}

/// The combined WRAM working set of a set of routines — the union of their
/// touched pages, which is what actually has to fit in I-RAM or BW-RAM once
/// they all move together. Page-granularity, so it is an upper bound: shared
/// pages are not double-counted, but a page only one byte of which is touched
/// still counts as a full 256 bytes.
pub const WramVerdict = struct {
    union_bytes: u32,
    union_pages: u32,
    fits_iram: bool,
    fits_bwram: bool,
};

pub const iram_bytes = core.profile.iram_bytes;
pub const bwram_bytes = core.profile.bwram_bytes;

pub fn wramVerdict(rows: []const RoutineRow) WramVerdict {
    var union_pages: core.profile.WramPages = @splat(0);
    for (rows) |r| {
        if (r.what != .code) continue;
        for (r.wram_pages, 0..) |w, i| union_pages[i] |= w;
    }
    const pages = core.profile.pageCount(union_pages);
    const bytes = pages * 256;
    return .{
        .union_bytes = bytes,
        .union_pages = pages,
        .fits_iram = bytes <= iram_bytes,
        .fits_bwram = bytes <= bwram_bytes,
    };
}

pub fn printByteCount(out: *std.Io.Writer, n: u32) !void {
    if (n >= 1024) {
        try out.print("{d:.1} KiB", .{@as(f64, @floatFromInt(n)) / 1024.0});
    } else {
        try out.print("{} B", .{n});
    }
}

pub fn printWramFootprint(out: *std.Io.Writer, fp: core.profile.WramFootprint) !void {
    if (fp.exact) {
        try printByteCount(out, fp.max_bytes);
    } else {
        try printByteCount(out, fp.min_bytes);
        try out.print("+ (up to ", .{});
        try printByteCount(out, fp.max_bytes);
        try out.print(")", .{});
    }
}
