; ModuleID = '/work/src/chall.c'
source_filename = "/work/src/chall.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@.str = private unnamed_addr constant [17 x i8] c"weave the seal> \00", align 1
@stdout = external global ptr, align 8
@stdin = external global ptr, align 8
@.str.1 = private unnamed_addr constant [3 x i8] c"\0D\0A\00", align 1
@.str.2 = private unnamed_addr constant [25 x i8] c"that is not a hand seal.\00", align 1
@.str.3 = private unnamed_addr constant [31 x i8] c"hand seal %ld/4 is malformed.\0A\00", align 1
@.str.4 = private unnamed_addr constant [28 x i8] c"jutsu complete. believe it.\00", align 1
@.str.5 = private unnamed_addr constant [10 x i8] c"HIBCHB26{\00", align 1
@.str.6 = private unnamed_addr constant [2 x i8] c"}\00", align 1

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main(i32 noundef %0, ptr noundef %1) #0 {
  %3 = alloca i32, align 4
  %4 = alloca i32, align 4
  %5 = alloca ptr, align 8
  %6 = alloca [64 x i8], align 16
  %7 = alloca i64, align 8
  store i32 0, ptr %3, align 4
  store i32 %0, ptr %4, align 4
  store ptr %1, ptr %5, align 8
  %8 = load i32, ptr %4, align 4
  %9 = icmp sgt i32 %8, 1
  br i1 %9, label %10, label %17

10:                                               ; preds = %2
  %11 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 0
  %12 = load ptr, ptr %5, align 8
  %13 = getelementptr inbounds ptr, ptr %12, i64 1
  %14 = load ptr, ptr %13, align 8
  %15 = call ptr @strncpy(ptr noundef %11, ptr noundef %14, i64 noundef 63) #5
  %16 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 63
  store i8 0, ptr %16, align 1
  br label %31

17:                                               ; preds = %2
  %18 = load ptr, ptr @stdout, align 8
  %19 = call i32 @fputs(ptr noundef @.str, ptr noundef %18)
  %20 = load ptr, ptr @stdout, align 8
  %21 = call i32 @fflush(ptr noundef %20)
  %22 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 0
  %23 = load ptr, ptr @stdin, align 8
  %24 = call ptr @fgets(ptr noundef %22, i32 noundef 64, ptr noundef %23)
  %25 = icmp ne ptr %24, null
  br i1 %25, label %27, label %26

26:                                               ; preds = %17
  store i32 1, ptr %3, align 4
  br label %46

27:                                               ; preds = %17
  %28 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 0
  %29 = call i64 @strcspn(ptr noundef %28, ptr noundef @.str.1) #6
  %30 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 %29
  store i8 0, ptr %30, align 1
  br label %31

31:                                               ; preds = %27, %10
  %32 = getelementptr inbounds [64 x i8], ptr %6, i64 0, i64 0
  %33 = call i64 @broken_seal(ptr noundef %32)
  store i64 %33, ptr %7, align 8
  %34 = load i64, ptr %7, align 8
  %35 = icmp slt i64 %34, 0
  br i1 %35, label %36, label %38

36:                                               ; preds = %31
  %37 = call i32 @puts(ptr noundef @.str.2)
  store i32 1, ptr %3, align 4
  br label %46

38:                                               ; preds = %31
  %39 = load i64, ptr %7, align 8
  %40 = icmp sgt i64 %39, 0
  br i1 %40, label %41, label %44

41:                                               ; preds = %38
  %42 = load i64, ptr %7, align 8
  %43 = call i32 (ptr, ...) @printf(ptr noundef @.str.3, i64 noundef %42)
  store i32 1, ptr %3, align 4
  br label %46

44:                                               ; preds = %38
  %45 = call i32 @puts(ptr noundef @.str.4)
  store i32 0, ptr %3, align 4
  br label %46

46:                                               ; preds = %44, %41, %36, %26
  %47 = load i32, ptr %3, align 4
  ret i32 %47
}

; Function Attrs: nounwind
declare ptr @strncpy(ptr noundef, ptr noundef, i64 noundef) #1

declare i32 @fputs(ptr noundef, ptr noundef) #2

declare i32 @fflush(ptr noundef) #2

declare ptr @fgets(ptr noundef, i32 noundef, ptr noundef) #2

; Function Attrs: nounwind readonly willreturn
declare i64 @strcspn(ptr noundef, ptr noundef) #3

; Function Attrs: noinline nounwind optnone uwtable
define internal i64 @broken_seal(ptr noundef %0) #0 {
  %2 = alloca i64, align 8
  %3 = alloca ptr, align 8
  %4 = alloca i64, align 8
  %5 = alloca i64, align 8
  %6 = alloca i32, align 4
  %7 = alloca i32, align 4
  %8 = alloca i32, align 4
  %9 = alloca i32, align 4
  store ptr %0, ptr %3, align 8
  store i64 9, ptr %4, align 8
  %10 = load ptr, ptr %3, align 8
  %11 = call i64 @strlen(ptr noundef %10) #6
  store i64 %11, ptr %5, align 8
  %12 = load i64, ptr %5, align 8
  %13 = load i64, ptr %4, align 8
  %14 = add i64 %13, 16
  %15 = add i64 %14, 1
  %16 = icmp ne i64 %12, %15
  br i1 %16, label %17, label %18

17:                                               ; preds = %1
  store i64 -1, ptr %2, align 8
  br label %67

18:                                               ; preds = %1
  %19 = load ptr, ptr %3, align 8
  %20 = load i64, ptr %4, align 8
  %21 = call i32 @memcmp(ptr noundef %19, ptr noundef @.str.5, i64 noundef %20) #6
  %22 = sext i32 %21 to i64
  %23 = icmp ne i64 %22, 0
  br i1 %23, label %24, label %25

24:                                               ; preds = %18
  store i64 -1, ptr %2, align 8
  br label %67

25:                                               ; preds = %18
  %26 = load ptr, ptr %3, align 8
  %27 = load i64, ptr %5, align 8
  %28 = getelementptr inbounds i8, ptr %26, i64 %27
  %29 = getelementptr inbounds i8, ptr %28, i64 -1
  %30 = call i32 @memcmp(ptr noundef %29, ptr noundef @.str.6, i64 noundef 1) #6
  %31 = sext i32 %30 to i64
  %32 = icmp ne i64 %31, 0
  br i1 %32, label %33, label %34

33:                                               ; preds = %25
  store i64 -1, ptr %2, align 8
  br label %67

34:                                               ; preds = %25
  %35 = load ptr, ptr %3, align 8
  %36 = load i64, ptr %4, align 8
  %37 = getelementptr inbounds i8, ptr %35, i64 %36
  %38 = getelementptr inbounds i8, ptr %37, i64 0
  call void @llvm.memcpy.p0.p0.i64(ptr align 4 %6, ptr align 1 %38, i64 4, i1 false)
  %39 = load ptr, ptr %3, align 8
  %40 = load i64, ptr %4, align 8
  %41 = getelementptr inbounds i8, ptr %39, i64 %40
  %42 = getelementptr inbounds i8, ptr %41, i64 4
  call void @llvm.memcpy.p0.p0.i64(ptr align 4 %7, ptr align 1 %42, i64 4, i1 false)
  %43 = load ptr, ptr %3, align 8
  %44 = load i64, ptr %4, align 8
  %45 = getelementptr inbounds i8, ptr %43, i64 %44
  %46 = getelementptr inbounds i8, ptr %45, i64 8
  call void @llvm.memcpy.p0.p0.i64(ptr align 4 %8, ptr align 1 %46, i64 4, i1 false)
  %47 = load ptr, ptr %3, align 8
  %48 = load i64, ptr %4, align 8
  %49 = getelementptr inbounds i8, ptr %47, i64 %48
  %50 = getelementptr inbounds i8, ptr %49, i64 12
  call void @llvm.memcpy.p0.p0.i64(ptr align 4 %9, ptr align 1 %50, i64 4, i1 false)
  %51 = load i32, ptr %6, align 4
  %52 = icmp ne i32 %51, 1681142642
  br i1 %52, label %53, label %54

53:                                               ; preds = %34
  store i64 1, ptr %2, align 8
  br label %67

54:                                               ; preds = %34
  %55 = load i32, ptr %7, align 4
  %56 = icmp ne i32 %55, 862483551
  br i1 %56, label %57, label %58

57:                                               ; preds = %54
  store i64 2, ptr %2, align 8
  br label %67

58:                                               ; preds = %54
  %59 = load i32, ptr %8, align 4
  %60 = icmp ne i32 %59, 1848731231
  br i1 %60, label %61, label %62

61:                                               ; preds = %58
  store i64 3, ptr %2, align 8
  br label %67

62:                                               ; preds = %58
  %63 = load i32, ptr %9, align 4
  %64 = icmp ne i32 %63, 1936864103
  br i1 %64, label %65, label %66

65:                                               ; preds = %62
  store i64 4, ptr %2, align 8
  br label %67

66:                                               ; preds = %62
  store i64 0, ptr %2, align 8
  br label %67

67:                                               ; preds = %66, %65, %61, %57, %53, %33, %24, %17
  %68 = load i64, ptr %2, align 8
  ret i64 %68
}

declare i32 @puts(ptr noundef) #2

declare i32 @printf(ptr noundef, ...) #2

; Function Attrs: nounwind readonly willreturn
declare i64 @strlen(ptr noundef) #3

; Function Attrs: nounwind readonly willreturn
declare i32 @memcmp(ptr noundef, ptr noundef, i64 noundef) #3

; Function Attrs: argmemonly nocallback nofree nounwind willreturn
declare void @llvm.memcpy.p0.p0.i64(ptr noalias nocapture writeonly, ptr noalias nocapture readonly, i64, i1 immarg) #4

attributes #0 = { noinline nounwind optnone uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #2 = { "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { nounwind readonly willreturn "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { argmemonly nocallback nofree nounwind willreturn }
attributes #5 = { nounwind }
attributes #6 = { nounwind readonly willreturn }

!llvm.module.flags = !{!0, !1, !2, !3, !4}
!llvm.ident = !{!5}

!0 = !{i32 1, !"wchar_size", i32 4}
!1 = !{i32 7, !"PIC Level", i32 2}
!2 = !{i32 7, !"PIE Level", i32 2}
!3 = !{i32 7, !"uwtable", i32 2}
!4 = !{i32 7, !"frame-pointer", i32 2}
!5 = !{!"Ubuntu clang version 15.0.7"}
