//! Bounded, observer-only logical-work markers. Marker meaning is configured,
//! never inferred to be a game's real update loop or performance deadline.
//! SPDX-License-Identifier: GPL-3.0-only
const std = @import("std");

pub const max_jobs: usize = 128;
pub const max_result_bytes: u16 = 256;

pub const Recipe = struct {
    start_pc: u24,
    end_pc: u24,
    result_offset: u32,
    result_bytes: u16,
    max_jobs: u16 = 64,
    /// Optional little-endian u16 within the configured result slice. Its
    /// meaning is supplied by the case; observing it does not establish that
    /// it is a game update counter or that two jobs are equivalent.
    sequence_u16_offset: ?u16 = null,
    /// Explicitly exclude at most one completion before any observed start in
    /// the measured epoch. This never grants a completed-job observation.
    allow_initial_unmatched_end: bool = false,

    pub fn validate(self: Recipe) !void {
        if (self.start_pc == self.end_pc) return error.AmbiguousMarker;
        if (self.result_bytes == 0 or self.result_bytes > max_result_bytes) return error.ResultRange;
        if (@as(u64, self.result_offset) + self.result_bytes > 0x20000) return error.ResultRange;
        if (self.max_jobs == 0 or self.max_jobs > 128) return error.RecordLimit;
        if (self.sequence_u16_offset) |offset| {
            if (@as(u32, offset) + 2 > self.result_bytes) return error.SequenceRange;
        }
    }
};

pub const Snapshot = struct {
    frame: u64,
    master_clock: u64,
    cpu_master_cycles: u64,
    gdma_master_cycles: u64,
    hdma_master_cycles: u64,
};

pub const Deadline = struct {
    frame: u64,
    /// The scheduler's nominal VBlank start, and when it actually dispatched
    /// that event. Atomic instructions/DMA can delay the latter.
    scheduled_master_clock: u64,
    observed_master_clock: u64,
};

pub const Job = struct {
    index: u32,
    start: Snapshot,
    end: ?Snapshot = null,
    result_sha256: ?[32]u8 = null,
    deadline: ?Deadline = null,
    sequence_at_start: ?u16 = null,
    sequence_at_end: ?u16 = null,
};

/// Only the end was observed. There is no known start, duration, result hash,
/// or deadline, and this event is excluded from the job records and counts.
pub const ExcludedInitialPrefix = struct {
    end: Snapshot,
    sequence_at_end: ?u16 = null,
};

pub const Failure = enum {
    invalid_recipe,
    nested_start,
    unmatched_end,
    record_limit,
    result_size_mismatch,
    nonmonotonic_clock,
    cycle_accounting_mismatch,
    invalid_deadline_clock,
};

pub const Observer = struct {
    recipe: Recipe,
    records: [max_jobs]Job = undefined,
    count: usize = 0,
    active: ?usize = null,
    failure: ?Failure = null,
    enabled: bool = false,
    epoch_initial_partial: bool = false,
    excluded_initial_prefix: ?ExcludedInitialPrefix = null,
    last_master_clock: ?u64 = null,
    last_snapshot: ?Snapshot = null,
    last_deadline_scheduled: ?u64 = null,

    fn observeClock(self: *Observer, clock: u64) bool {
        if (self.last_master_clock) |last| if (clock < last) {
            self.failure = .nonmonotonic_clock;
            return false;
        };
        self.last_master_clock = clock;
        return true;
    }

    pub fn init(recipe: Recipe) Observer {
        var out: Observer = .{ .recipe = recipe };
        recipe.validate() catch {
            out.failure = .invalid_recipe;
        };
        return out;
    }

    /// Discard warm-up observations at the same boundary as the cycle epoch.
    /// A completion without a new start fails closed unless its exclusion is
    /// explicitly enabled by the recipe. Physical-frame partiality is separate.
    pub fn beginEpoch(self: *Observer, initial_partial: bool) void {
        self.* = init(self.recipe);
        self.enabled = true;
        self.epoch_initial_partial = initial_partial;
    }

    /// Called immediately before an actual opcode executes. The completion
    /// marker must follow the result-producing instruction in the recipe.
    pub fn onPc(self: *Observer, pc: u24, now: Snapshot, result: []const u8) void {
        if (!self.enabled or self.failure != null) return;
        if (pc != self.recipe.start_pc and pc != self.recipe.end_pc) return;
        const sequence: ?u16 = if (self.recipe.sequence_u16_offset) |offset| blk: {
            if (result.len != self.recipe.result_bytes) {
                self.failure = .result_size_mismatch;
                return;
            }
            break :blk std.mem.readInt(u16, result[offset..][0..2], .little);
        } else null;
        if (!self.observeClock(now.master_clock)) return;
        if (self.last_snapshot) |last| {
            if (now.cpu_master_cycles < last.cpu_master_cycles or now.gdma_master_cycles < last.gdma_master_cycles or now.hdma_master_cycles < last.hdma_master_cycles) {
                self.failure = .nonmonotonic_clock;
                return;
            }
        }
        self.last_snapshot = now;
        if (pc == self.recipe.start_pc) {
            if (self.active != null) {
                self.failure = .nested_start;
                return;
            }
            if (self.count >= self.recipe.max_jobs) {
                self.failure = .record_limit;
                return;
            }
            self.records[self.count] = .{ .index = @intCast(self.count), .start = now, .sequence_at_start = sequence };
            self.active = self.count;
            self.count += 1;
        } else if (pc == self.recipe.end_pc) {
            const index = self.active orelse {
                if (self.recipe.allow_initial_unmatched_end and self.count == 0 and self.excluded_initial_prefix == null) {
                    if (result.len != self.recipe.result_bytes) {
                        self.failure = .result_size_mismatch;
                        return;
                    }
                    self.excluded_initial_prefix = .{ .end = now, .sequence_at_end = sequence };
                    return;
                }
                self.failure = .unmatched_end;
                return;
            };
            const job = &self.records[index];
            if (result.len != self.recipe.result_bytes) {
                self.failure = .result_size_mismatch;
                return;
            }
            if (now.master_clock < job.start.master_clock or
                now.cpu_master_cycles < job.start.cpu_master_cycles or
                now.gdma_master_cycles < job.start.gdma_master_cycles or
                now.hdma_master_cycles < job.start.hdma_master_cycles)
            {
                self.failure = .nonmonotonic_clock;
                return;
            }
            const parts: u128 = @as(u128, now.cpu_master_cycles - job.start.cpu_master_cycles) +
                (now.gdma_master_cycles - job.start.gdma_master_cycles) +
                (now.hdma_master_cycles - job.start.hdma_master_cycles);
            if (parts != now.master_clock - job.start.master_clock) {
                self.failure = .cycle_accounting_mismatch;
                return;
            }
            var hash: [32]u8 = undefined;
            std.crypto.hash.sha2.Sha256.hash(result, &hash, .{});
            job.end = now;
            job.result_sha256 = hash;
            job.sequence_at_end = sequence;
            self.active = null;
        }
    }

    /// Every job is assigned its first subsequent VBlank, even if it completed
    /// before that boundary. No extra execution is added to obtain a deadline;
    /// a capture ending before it leaves the deadline explicitly unresolved.
    pub fn onVBlank(self: *Observer, frame: u64, scheduled: u64, observed: u64) void {
        if (!self.enabled or self.failure != null) return;
        if (observed < scheduled or (self.last_deadline_scheduled != null and scheduled <= self.last_deadline_scheduled.?)) {
            self.failure = .invalid_deadline_clock;
            return;
        }
        if (!self.observeClock(observed)) return;
        self.last_deadline_scheduled = scheduled;
        for (self.records[0..self.count]) |*job| {
            if (job.deadline == null and job.start.master_clock < observed) {
                job.deadline = .{ .frame = frame, .scheduled_master_clock = scheduled, .observed_master_clock = observed };
            }
        }
    }
};

fn sample(clock: u64, cpu: u64, gdma: u64, hdma: u64) Snapshot {
    return .{ .frame = 0, .master_clock = clock, .cpu_master_cycles = cpu, .gdma_master_cycles = gdma, .hdma_master_cycles = hdma };
}
const test_recipe: Recipe = .{ .start_pc = 0x8000, .end_pc = 0x8010, .result_offset = 0, .result_bytes = 2 };

test "probe: recipe bounds are explicit and reject ambiguous markers" {
    try test_recipe.validate();
    var bad = test_recipe;
    bad.end_pc = bad.start_pc;
    try std.testing.expectError(error.AmbiguousMarker, bad.validate());
    bad = test_recipe;
    bad.result_bytes = 0;
    try std.testing.expectError(error.ResultRange, bad.validate());
    bad.result_bytes = 257;
    try std.testing.expectError(error.ResultRange, bad.validate());
    bad = test_recipe;
    bad.result_offset = 0x1FFFF;
    try std.testing.expectError(error.ResultRange, bad.validate());
    bad.result_offset = 0xFFFFFFFF;
    try std.testing.expectError(error.ResultRange, bad.validate());
    bad = test_recipe;
    bad.max_jobs = 129;
    try std.testing.expectError(error.RecordLimit, bad.validate());
    bad = test_recipe;
    bad.sequence_u16_offset = 1;
    try std.testing.expectError(error.SequenceRange, bad.validate());
    bad.result_bytes = 256;
    bad.sequence_u16_offset = 254;
    try bad.validate();
    bad.sequence_u16_offset = 255;
    try std.testing.expectError(error.SequenceRange, bad.validate());
}

test "probe: sequence observation reads both marker boundaries without interpreting wrap" {
    var recipe = test_recipe;
    recipe.result_bytes = 4;
    recipe.sequence_u16_offset = 1;
    var p = Observer.init(recipe);
    p.beginEpoch(false);
    p.onPc(recipe.start_pc, sample(100, 0, 0, 0), &.{ 0xAA, 0xFF, 0xFF, 0xBB });
    p.onPc(recipe.end_pc, sample(140, 40, 0, 0), &.{ 0xAA, 0, 0, 0xBB });
    try std.testing.expect(p.failure == null);
    try std.testing.expectEqual(@as(?u16, 0xFFFF), p.records[0].sequence_at_start);
    try std.testing.expectEqual(@as(?u16, 0), p.records[0].sequence_at_end);
    p.beginEpoch(false);
    try std.testing.expectEqual(@as(usize, 0), p.count);
    p.onPc(recipe.start_pc, sample(200, 0, 0, 0), &.{ 0, 1, 2 });
    try std.testing.expectEqual(Failure.result_size_mismatch, p.failure.?);
}

test "probe: absent sequence observation preserves legacy marker inputs" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(false);
    p.onPc(test_recipe.start_pc, sample(100, 0, 0, 0), &.{});
    p.onPc(test_recipe.end_pc, sample(110, 10, 0, 0), &.{ 1, 2 });
    try std.testing.expect(p.failure == null);
    try std.testing.expect(p.records[0].sequence_at_start == null);
    try std.testing.expect(p.records[0].sequence_at_end == null);
}

test "probe: completed job records independent exclusive time and result digest" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(true);
    p.onPc(0x8000, sample(100, 10, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(140, 30, 12, 8), &.{ 3, 4 });
    try std.testing.expect(p.failure == null);
    try std.testing.expect(p.active == null);
    try std.testing.expectEqual(@as(usize, 1), p.count);
    try std.testing.expect(p.records[0].deadline == null);
    p.onVBlank(0, 200, 206);
    try std.testing.expectEqual(@as(u64, 200), p.records[0].deadline.?.scheduled_master_clock);
    var expected: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(&.{ 3, 4 }, &expected, .{});
    try std.testing.expectEqualSlices(u8, &expected, &p.records[0].result_sha256.?);
}

test "probe: deadline can precede completion and is never moved to a later frame" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 0, 0, 0), &.{ 1, 2 });
    p.onVBlank(1, 200, 206);
    p.onVBlank(2, 400, 402);
    p.onPc(0x8010, sample(500, 300, 100, 0), &.{ 1, 2 });
    try std.testing.expect(p.failure == null);
    try std.testing.expectEqual(@as(u64, 200), p.records[0].deadline.?.scheduled_master_clock);
    try std.testing.expect(p.records[0].end.?.master_clock > p.records[0].deadline.?.observed_master_clock);
}

test "probe: disabled warmup is ignored and a new epoch resets observations" {
    var p = Observer.init(test_recipe);
    p.onPc(0x8010, sample(20, 20, 0, 0), &.{ 1, 2 });
    try std.testing.expect(p.failure == null);
    try std.testing.expectEqual(@as(usize, 0), p.count);
    p.beginEpoch(false);
    p.onPc(0x8010, sample(20, 20, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.unmatched_end, p.failure.?);
    p.beginEpoch(false);
    try std.testing.expect(p.failure == null);
    p.onPc(0x8000, sample(30, 0, 0, 0), &.{ 1, 2 });
    try std.testing.expect(p.active != null); // an incomplete job is retained
    try std.testing.expect(p.records[0].end == null);
}

test "probe: initial unmatched end exclusion is opt-in and never consumes a job" {
    try std.testing.expect(!test_recipe.allow_initial_unmatched_end);
    var strict = Observer.init(test_recipe);
    strict.beginEpoch(true);
    strict.onPc(test_recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.unmatched_end, strict.failure.?);
    try std.testing.expect(strict.excluded_initial_prefix == null);

    var recipe = test_recipe;
    recipe.allow_initial_unmatched_end = true;
    recipe.max_jobs = 1;
    for ([_]?u16{ null, 0 }) |sequence_offset| {
        recipe.sequence_u16_offset = sequence_offset;
        var p = Observer.init(recipe);
        p.beginEpoch(false);
        p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 0x34, 0x12 });
        try std.testing.expect(p.failure == null);
        try std.testing.expect(!p.epoch_initial_partial);
        try std.testing.expectEqual(@as(usize, 0), p.count);
        try std.testing.expect(p.active == null);
        const prefix = p.excluded_initial_prefix.?;
        try std.testing.expectEqual(@as(u64, 20), prefix.end.master_clock);
        try std.testing.expectEqual(if (sequence_offset != null) @as(?u16, 0x1234) else null, prefix.sequence_at_end);
        p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 0x35, 0x12 });
        p.onPc(recipe.end_pc, sample(70, 40, 12, 8), &.{ 0x36, 0x12 });
        try std.testing.expect(p.failure == null);
        try std.testing.expectEqual(@as(usize, 1), p.count);
        try std.testing.expectEqual(@as(u32, 0), p.records[0].index);
        try std.testing.expectEqual(@as(u64, 30), p.records[0].start.master_clock);
        try std.testing.expectEqual(@as(u64, 70), p.records[0].end.?.master_clock);
        try std.testing.expect(p.records[0].result_sha256 != null);
        p.onPc(recipe.start_pc, sample(80, 50, 12, 8), &.{ 1, 2 });
        try std.testing.expectEqual(Failure.record_limit, p.failure.?);
        try std.testing.expectEqual(@as(usize, 1), p.count);
    }
}

test "probe: prefix exclusion rejects a second end or any end after a started job" {
    var recipe = test_recipe;
    recipe.allow_initial_unmatched_end = true;
    var p = Observer.init(recipe);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.end_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.unmatched_end, p.failure.?);
    try std.testing.expectEqual(@as(usize, 0), p.count);
    try std.testing.expectEqual(@as(u64, 20), p.excluded_initial_prefix.?.end.master_clock);
    for ([_]bool{ false, true }) |include_prefix| {
        p.beginEpoch(false);
        if (include_prefix) p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
        p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
        p.onPc(recipe.end_pc, sample(40, 30, 0, 0), &.{ 1, 2 });
        p.onPc(recipe.end_pc, sample(50, 40, 0, 0), &.{ 1, 2 });
        try std.testing.expectEqual(Failure.unmatched_end, p.failure.?);
        try std.testing.expectEqual(include_prefix, p.excluded_initial_prefix != null);
        try std.testing.expectEqual(@as(usize, 1), p.count);
    }
}

test "probe: prefix exclusion preserves nested-start accounting and result checks" {
    var recipe = test_recipe;
    recipe.allow_initial_unmatched_end = true;
    var p = Observer.init(recipe);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(40, 30, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nested_start, p.failure.?);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.end_pc, sample(40, 21, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.cycle_accounting_mismatch, p.failure.?);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(30, 9, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nonmonotonic_clock, p.failure.?);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.end_pc, sample(40, 30, 0, 0), &.{1});
    try std.testing.expectEqual(Failure.result_size_mismatch, p.failure.?);
    for ([_]?u16{ null, 0 }) |sequence_offset| {
        recipe.sequence_u16_offset = sequence_offset;
        p = Observer.init(recipe);
        p.beginEpoch(false);
        p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{1});
        try std.testing.expectEqual(Failure.result_size_mismatch, p.failure.?);
        try std.testing.expect(p.excluded_initial_prefix == null);
        try std.testing.expectEqual(@as(usize, 0), p.count);
    }
    recipe.sequence_u16_offset = 1;
    p = Observer.init(recipe);
    p.beginEpoch(false);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.invalid_recipe, p.failure.?);
    try std.testing.expect(p.excluded_initial_prefix == null);
}

test "probe: a new epoch resets excluded prefix and its one-end allowance" {
    var recipe = test_recipe;
    recipe.allow_initial_unmatched_end = true;
    var p = Observer.init(recipe);
    p.beginEpoch(true);
    p.onPc(recipe.end_pc, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(recipe.start_pc, sample(30, 20, 0, 0), &.{ 1, 2 });
    p.onVBlank(1, 40, 40);
    p.onPc(recipe.start_pc, sample(50, 40, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nested_start, p.failure.?);
    p.beginEpoch(false);
    try std.testing.expect(p.failure == null);
    try std.testing.expect(p.excluded_initial_prefix == null);
    try std.testing.expect(p.active == null);
    try std.testing.expectEqual(@as(usize, 0), p.count);
    try std.testing.expect(p.last_master_clock == null);
    try std.testing.expect(p.last_snapshot == null);
    try std.testing.expect(p.last_deadline_scheduled == null);
    try std.testing.expect(!p.epoch_initial_partial);
    p.onPc(recipe.end_pc, sample(10, 0, 0, 0), &.{ 3, 4 });
    try std.testing.expect(p.failure == null);
    try std.testing.expectEqual(@as(u64, 10), p.excluded_initial_prefix.?.end.master_clock);
    try std.testing.expectEqual(@as(usize, 0), p.count);
}

test "probe: nested start and record limit fail closed" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(10, 0, 0, 0), &.{ 1, 2 });
    p.onPc(0x8000, sample(20, 10, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nested_start, p.failure.?);
    var one = test_recipe;
    one.max_jobs = 1;
    p = Observer.init(one);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(10, 0, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(20, 10, 0, 0), &.{ 1, 2 });
    p.onPc(0x8000, sample(30, 20, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.record_limit, p.failure.?);
    try std.testing.expectEqual(@as(usize, 1), p.count);
}

test "probe: counter mismatch and result size errors cannot produce valid evidence" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 20, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(110, 19, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nonmonotonic_clock, p.failure.?);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 20, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(110, 21, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.cycle_accounting_mismatch, p.failure.?);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 20, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(110, 30, 0, 0), &.{1});
    try std.testing.expectEqual(Failure.result_size_mismatch, p.failure.?);
}

test "probe: time cannot move backward across jobs or deadline callbacks" {
    var p = Observer.init(test_recipe);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 0, 0, 0), &.{ 1, 2 });
    p.onVBlank(0, 200, 200);
    p.onPc(0x8010, sample(150, 50, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nonmonotonic_clock, p.failure.?);
    p.beginEpoch(false);
    p.onPc(0x8000, sample(100, 0, 0, 0), &.{ 1, 2 });
    p.onPc(0x8010, sample(120, 20, 0, 0), &.{ 1, 2 });
    p.onPc(0x8000, sample(110, 21, 0, 0), &.{ 1, 2 });
    try std.testing.expectEqual(Failure.nonmonotonic_clock, p.failure.?);
    p.beginEpoch(false);
    p.onVBlank(0, 100, 100);
    p.onVBlank(1, 90, 110);
    try std.testing.expectEqual(Failure.invalid_deadline_clock, p.failure.?);
}
