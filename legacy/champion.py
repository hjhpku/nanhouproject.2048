# coding=utf-8
# 更新：增加对面空格数小于等于2时往对面落子
# 实现了alpha-beta剪枝、更高效的MyChessboard棋盘类、优化的价值函数、启发式向对方落子或防止对方在己方落子的策略
# 此版本价值函数是“激进的”
import random
import itertools
import time

valueValue = [1.0, 2.5, 6.25, 15.625, 39.0625, 97.65625, 244.140625, 610.3515625, 1525.87890625 * 1.25,
              3814.697265625 * 1.5, 1145141919810]  # 棋子大小价值对应表


# 我们使用的Chessboard，用于在内部模拟棋盘变化
class MyChessboard:
    def __init__(self, array, board=None):
        """
        -> 初始化棋盘
        """
        self.array = array  # 随机序列
        if board is None:
            self.board = [(0, x < 8 // 2) for y in range(4) for x in range(8)]
        elif isinstance(board, MyChessboard):
            self.board = board.board[:]
        else:
            self.board = [(board.getValue((y, x)), board.getBelong((y, x))) for y in range(4) for x in
                          range(8)]  # 棋盘所有棋子

    def add(self, belong, position, value=1):
        """
        -> 在指定位置下棋
        """
        belong = position[1] < 8 // 2  # 重定义棋子的归属
        self.board[position[1] + position[0] * 8] = (value, belong)

    # XZH的旧版move
    def _move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        """

        def move_one(y, x, eaten):  # 移动单个子
            if not self.board[x + y * 8][0] or self.board[x + y * 8][1] != belong:  # 空格或非我方棋子
                return False
            bias = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 不同方向的偏移量
            y_, x_ = y, x
            next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            while 0 <= next_y < 4 and 0 <= next_x < 8 and \
                    not self.board[next_x + next_y * 8][0] and \
                    belong == self.board[next_x + next_y * 8][1]:  # 是我方空格
                y_, x_ = next_y, next_x
                next_y, next_x = y_ + bias[direction][0], x_ + bias[direction][1]
            if 0 <= next_y < 4 and 0 <= next_x < 8 and \
                    self.board[x + y * 8][0] == self.board[next_x + next_y * 8][0] and (
                    next_x, next_y) not in eaten:  # 满足吃棋条件
                eaten.add((next_x, next_y))
                # 清空原来的位置
                self.board[x + y * 8] = (0, x < 8 // 2)
                # 合并新的子
                self.board[next_x + next_y * 8] = (self.board[next_x + next_y * 8][0] + 1, belong)
                return True
            elif y_ != y or x_ != x:  # 不吃棋但移动了
                value = self.board[x + y * 8][0]
                # 清空原来的位置
                self.board[x + y * 8] = (0, x < 8 // 2)
                # 占领新的的位置
                self.board[x_ + y_ * 8] = (value, belong)
                return True
            else:  # 没有移动
                return False

        eaten = set()
        change = False
        if direction == 0:
            for x in range(8):
                for y in range(4):
                    if move_one(y, x, eaten): change = True
        elif direction == 1:
            for x in range(8):
                for y in range(4 - 1, -1, -1):
                    if move_one(y, x, eaten): change = True
        elif direction == 2:
            for y in range(4):
                for x in range(8):
                    if move_one(y, x, eaten): change = True
        elif direction == 3:
            for y in range(4):
                for x in range(8 - 1, -1, -1):
                    if move_one(y, x, eaten): change = True

        return change

    # CYB的新版move
    def move(self, belong, direction):
        """
        -> 向指定方向合并, 返回是否变化
        0, 1, 2, 3 分别代指 上, 下, 左, 右
        每个self.board上的 (8y+x) 格都是 (log_2 绝对Value, belong) 的tuple
        """
        change = False  # 返回是否变化

        if belong:  # 先手移动
            if direction == 0:  # 向上移动

                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填

                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

            elif direction == 1:  # 向下移动
                for x in range(4):  # 枚举先手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, True)  # 填

                for x in range(4, 8):  # 枚举后手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, False)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

            elif direction == 2:  # 向左移动, 采用新的
                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, -1  # 设置临时固定格
                    if self.board[eightY + 4][1]:
                        upBound = 5
                    else:
                        upBound = 4
                    for x in range(upBound):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格上移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(tempX + 1, x):  # 填充固定格到扫描格之间的位置
                                    self.board[eightY + _] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if tempX != -1:  # 如果不是一列空的
                        for _ in range(tempX + 1, 4):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, True)  # 填
                        if tempX < 4 and upBound == 5:  # 第五格退出先手棋子后属于对方
                            self.board[eightY + 4] = (0, False)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 4, eightY + 8):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

            elif direction == 3:  # 向右移动
                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 7, eightY + 3, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if pieceBelong and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, False)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, True)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

                    tempValue, tempX = self.board[eightY + 4][0], 4  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(3, -1, -1):  # 从右至左枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, True)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, True)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                            else:  # 如果扫描格为后手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, True)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                    if not (tempX == 4 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY, eightY + tempX):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, True)  # 填

        else:  # 后手移动
            if direction == 0:  # 向上移动
                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, -8  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY + 8, eightY, 8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY += 8  # 固定格上移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != -8:  # 如果不是一列空的
                        for _ in range(tempY + 8, 32, 8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填

                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(0, 32, 8):  # 从上至下枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为后手方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY - 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

            elif direction == 1:  # 向下移动
                for x in range(4, 8):  # 枚举后手的列
                    tempValue, tempY = -1, 32  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举后手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(tempY - 8, eightY, -8):  # 填充固定格到扫描格之间的位置
                                    self.board[_ + x] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempY = eightY  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[tempY + x] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempY -= 8  # 固定格下移
                                    self.board[tempY + x] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempY != eightY:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempY != 32:  # 如果不是一列空的
                        for _ in range(tempY - 8, -8, -8):  # 填充固定格到棋盘边缘
                            self.board[_ + x] = (0, False)  # 填

                for x in range(4):  # 枚举先手的列
                    lastValue = -1  # 设置临时固定格
                    for eightY in range(24, -8, -8):  # 从下至上枚举先手的行
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[eightY + x] = (0, True)  # 扫描格变空
                            self.board[eightY + 8 + x] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

            elif direction == 2:  # 向左移动
                for eightY in range(0, 32, 8):  # 枚举行
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY, eightY + 4):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus - 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

                    tempValue, tempX = self.board[eightY + 3][0], 3  # 设置临时固定格
                    if tempValue == 0:
                        tempValue = -1
                    for x in range(4, 8):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + tempX + 1, eightY + x):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -2  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX += 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if not (tempX == 3 and tempValue == -1):  # 如果不是一列空的
                        for _ in range(eightY + tempX + 1, eightY + 8):  # 填充固定格到棋盘边缘
                            self.board[_] = (0, False)  # 填

            elif direction == 3:  # 向右移动
                for eightY in range(0, 32, 8):  # 枚举行
                    tempValue, tempX = -1, 8  # 设置临时固定格
                    if self.board[eightY + 3][1]:
                        upBound = 3
                    else:
                        upBound = 2
                    for x in range(7, upBound, -1):  # 从左至右枚举先手的列
                        pieceValue, pieceBelong = self.board[eightY + x]  # 读取扫描格
                        if pieceValue != 0:  # 如果扫描棋子非零
                            if pieceBelong:  # 如果扫描棋子是先手方
                                for _ in range(eightY + x + 1, eightY + tempX):  # 填充固定格到扫描格之间的位置
                                    self.board[_] = (0, False)  # 填
                                tempValue = pieceValue  # 更新固定格数值
                                tempX = x  # 更新固定格位置
                            else:  # 如果扫描格为后手方
                                if pieceValue == tempValue:  # 如果扫描棋子能吃掉固定棋子
                                    self.board[eightY + tempX] = (tempValue + 1, False)  # 吃
                                    change = True  # 产生了修改
                                    tempValue = -1  # 重置临时固定棋子数值
                                else:  # 如果扫描棋子不能吃掉固定棋子
                                    tempX -= 1  # 固定格左移
                                    self.board[eightY + tempX] = (pieceValue, False)  # 移
                                    tempValue = pieceValue  # 改变固定棋子数值
                                    if tempX != x:  # 如果真的发生了移动
                                        change = True  # 产生了修改
                    if tempX != 8:  # 如果不是一列空的
                        for _ in range(4, tempX):  # 填充固定格到棋盘边缘
                            self.board[eightY + _] = (0, False)  # 填
                        if tempX > 3 and upBound == 2:  # 第三格退出先手棋子后属于对方
                            self.board[eightY + 3] = (0, True)  # 填
                    lastValue = -1  # 设置临时固定格
                    for xPlus in range(eightY + 3, eightY - 1, -1):  # 枚举后手的列
                        pieceValue, pieceBelong = self.board[xPlus]  # 读取扫描格
                        if (not pieceBelong) and lastValue == pieceValue:  # 如果扫描格为我方且可吃
                            self.board[xPlus] = (0, True)  # 扫描格变空
                            self.board[xPlus + 1] = (pieceValue + 1, False)  # 固定格
                            pieceValue = -1  # 间接重置固定格数值
                            change = True
                        lastValue = pieceValue  # 更新固定格数值

        return change

    def getBelong(self, position):
        """
        -> 返回归属
        """
        return self.board[position[1] + position[0] * 8][1]

    def getValue(self, position):
        """
        -> 返回数值
        """
        return self.board[position[1] + position[0] * 8][0]

    def getNone(self, belong):
        """
        -> 返回某方的全部空位列表
        """
        return [(row, column) for row in range(4) for column in range(8 // 2) if self.board[column + row * 8][0] == 0] \
            if belong else \
            [(row, column) for row in range(4) for column in range(8 // 2, 8) if self.board[column + row * 8][0] == 0]

    def getNext(self, belong, currentRound):
        """
        -> 根据随机序列得到在本方领域允许下棋的位置
        """
        available = [(row, column) for row in range(4) for column in range(8) \
                     if ((column < 8 // 2) == belong) and self.board[column + row * 8][0] == 0]
        if not belong: available.reverse()  # 后手序列翻转
        return available[self.array[currentRound] % len(available)] if available != [] else ()

    def copy(self):
        """
        -> 返回一个对象拷贝
        """
        new = MyChessboard(self.array, self)
        return new

    def __repr__(self):
        """
        -> 打印棋盘, + 代表先手, - 代表后手
        """
        string = ''
        for t in range(4 * 8):
            string += ('+' if self.board[t][1] else '-') + str(self.board[t][0]).zfill(2) + ' '
            if (t + 1) % 8 == 0:
                string += '\n'
        return string

    __str__ = __repr__

    # 塞进来的东西
    def oppoPosition(self, currentPlayer):  # 输入盘面, 判断最危险的对立
        oppoSet = set()
        if currentPlayer:
            xRange = range(3, 8)
            xRange2 = range(4, 8)
        else:
            xRange = range(5)
            xRange2 = range(4)

        for eightY in range(0, 32, 8):
            alarmX, alarmValue, alarmBelong = -1, -1, None
            for x in xRange:
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 3:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmX + 1, x):
                            oppoSet.add((eightY // 8, _))
                if tempValue > 0:
                    alarmX, alarmValue, alarmBelong = x, tempValue, tempBelong
        for x in xRange2:
            alarmEightY, alarmValue, alarmBelong = -8, -1, None
            for eightY in range(0, 32, 8):
                tempValue, tempBelong = self.board[eightY + x]
                if tempValue > 3:
                    if alarmValue == tempValue and alarmBelong != tempBelong:
                        for _ in range(alarmEightY // 8 + 1, eightY // 8):
                            oppoSet.add((_, x))
                if tempValue > 0:
                    alarmEightY, alarmValue, alarmBelong = eightY, tempValue, tempBelong
        return list(oppoSet)

    def getPosList(self, isFirst, currentPlayer, currentRound):
        posList = self.oppoPosition(currentPlayer)
        if currentPlayer == isFirst and posList:
            return posList  # 发现危险对立直接返回

        # 寻找可能较优的在对方棋盘落子的位点并加入搜索
        Nones = self.getNone(not currentPlayer)
        lenNonself = len(Nones)
        if currentPlayer == isFirst and lenNonself < 6:
            for (y, x) in Nones:
                # 寻找能堵塞对方移动的位点
                if ((y == 0 or self.board[(y - 1) * 8 + x][0] > 4) and \
                        (y == 3 or self.board[(y + 1) * 8 + x][0] > 4)) \
                        or ((x == 0 or self.board[y * 8 + (x - 1)][0] > 4) and\
                        (x == 7 or self.board[y * 8 + (x + 1)][0] > 4)):
                    # posList.append((y, x))
                    return [(y, x)]
        
        lenSelf = len(self.getNone(currentPlayer))
        if lenNonself and lenSelf < 3: # 我方空格数小于3时防御性塞对面
            return [Nones[0]]

        Next = self.getNext(currentPlayer, currentRound)
        posList += [Next] if Next != () else []  # 己方落子位置
        if currentPlayer == isFirst and 0 < lenNonself <= 2:  # 当对面空格较少时，考虑往对面落子
            posList.extend(Nones)
        elif lenNonself:  # 当被迫落子，或者我方空格数小于6时，或者即将生成的子恰位于对立处，往对方落子的情况随机加一个
            if not posList or lenSelf < 6:
                posList.append(Nones[0])
            elif Next != ():
                up, down, left, right = (-1, None), (-1, None), (-1, None), (-1, None)
                for y in range(Next[0] - 1, -1, -1):
                    if self.board[y * 8 + Next[1]][0]:
                        up = self.board[y * 8 + Next[1]]
                        break
                for y in range(Next[0] + 1, 4):
                    if self.board[y * 8 + Next[1]][0]:
                        down = self.board[y * 8 + Next[1]]
                        break
                for x in range(Next[1] - 1, -1, -1):
                    if self.board[Next[0] * 8 + x][0]:
                        left = self.board[Next[0] * 8 + x]
                        break
                    elif self.board[Next[0] * 8 + x][1] != currentPlayer:
                        break
                for x in range(Next[1] + 1, 8):
                    if self.board[Next[0] * 8 + x][0]:
                        right = self.board[Next[0] * 8 + x]
                        break
                    elif self.board[Next[0] * 8 + x][1] != currentPlayer:
                        break
                if (up[0] != -1 and down[0] != -1 and up[0] == down[0] and up[1] != down[1]) \
                        or (left[0] != -1 and right[0] != -1 and left[0] == right[0] and left[1] != right[1]):
                    posList.append(Nones[0])
        return posList

    def evaluate(self, isFirst, whoNext):
        """
        评估一个盘面的价值函数
        :return: 盘面的价值
        """
        value = 0
        for eightY in range(0, 32, 8):
            for x in range(8):
                position = eightY + x
                chessValue, chessBelong = self.board[position]
                if chessValue != 0:
                    if chessBelong == isFirst:  # isMyChess
                        valuePlus = valueValue[chessValue]
                        if isFirst:
                            if x > 3:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                                valuePlus *= 4
                            if x > 4:
                                valuePlus *= 2

                            if x != 7:
                                rightValue, rightBelong = self.board[position + 1]
                            if chessValue >= 2 and \
                                    ((eightY != 0 and self.board[position - 8] == (chessValue, True))
                                     or (eightY != 24 and self.board[position + 8] == (chessValue, True))
                                     or (x != 0 and self.board[position - 1] == (chessValue, True))
                                     or (x != 7 and (rightValue, rightBelong) == (chessValue, True))):  # 相同子相邻加成，增强种田力
                                valuePlus *= 1.25
                            if whoNext == False and \
                                    ((eightY != 0 and self.board[position - 8] == (chessValue, False))
                                     or (eightY != 24 and self.board[position + 8] == (chessValue, False))
                                     or (x != 0 and self.board[position - 1] == (chessValue, False))
                                     or (x != 7 and (rightValue, rightBelong) == (chessValue, False))):  # 相同子相邻加成，增强种田力
                                valuePlus *= -1

                            if 2 < x < 5 and rightBelong == False:
                                if rightValue + 1 == chessValue:
                                    valuePlus *= 0.99
                                elif 0 < rightValue == chessValue + 1:
                                    valuePlus *= 1.01
                        else:
                            if x < 4:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                                valuePlus *= 4
                            if x < 3:
                                valuePlus *= 2

                            if x != 0:
                                leftValue, leftBelong = self.board[position - 1]
                            if chessValue >= 2 and \
                                    ((eightY != 0 and self.board[position - 8] == (chessValue, False))
                                     or (eightY != 24 and self.board[position + 8] == (chessValue, False))
                                     or (x != 0 and (leftValue, leftBelong) == (chessValue, False))
                                     or (x != 7 and self.board[position + 1] == (chessValue, False))):  # 相同子相邻加成，增强种田力
                                valuePlus *= 1.25
                            if whoNext == True and \
                                    ((eightY != 0 and self.board[position - 8] == (chessValue, True))
                                     or (eightY != 24 and self.board[position + 8] == (chessValue, True))
                                     or (x != 0 and (leftValue, leftBelong) == (chessValue, True))
                                     or (x != 7 and self.board[position + 1] == (chessValue, True))):  # 相同子相邻加成，增强种田力
                                valuePlus *= -1

                            if 2 < x < 5 and leftBelong == True:
                                if leftValue + 1 == chessValue:
                                    valuePlus *= 0.99
                                elif 0 < leftValue == chessValue + 1:
                                    valuePlus *= 1.01

                    else:
                        valuePlus = -valueValue[chessValue]
                        if isFirst:
                            if x < 4:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                                valuePlus *= 4
                            if x < 3:  # 当棋子处在我方内部时增大价值，增强防守性
                                valuePlus *= 2
                        else:
                            if x > 3:  # 当棋子入侵对方或我方被入侵时增大价值，增强进攻性
                                valuePlus *= 4
                            if x > 4:  # 当棋子处在我方内部时增大价值，增强防守性
                                valuePlus *= 2
                    value += valuePlus
        return value

    def evaluate0(self, isFirst, whoNext):
        """
        评估一个盘面的价值函数（标准）
        :return: 盘面的价值
        """
        value = 0
        for eightY in range(0, 32, 8):
            for x in range(8):
                position = eightY + x
                chessValue, chessBelong = self.board[position]
                if chessValue != 0:
                    valuePlus = (1 if chessBelong == isFirst else -1) * 16 ** chessValue
                    if chessBelong == isFirst and whoNext != isFirst and \
                            ((eightY != 0 and self.board[position - 8] == (chessValue, not isFirst))
                             or (eightY != 24 and self.board[position + 8] == (chessValue, not isFirst))
                             or (x != 0 and self.board[position - 1] == (chessValue, not isFirst))
                             or (x != 7 and self.board[position + 1] == (chessValue, not isFirst))):  # 相同子相邻加成，增强种田力
                        valuePlus *= -1
                    value += valuePlus
        return value
    def evaluate1(self, isFirst, whoNext):
        """
        评估一个盘面的价值函数（标准）
        :return: 盘面的价值
        """
        value = 0
        for eightY in range(0, 32, 8):
            for x in range(8):
                position = eightY + x
                chessValue, chessBelong = self.board[position]
                if chessValue != 0:
                    valuePlus = (1 if chessBelong == isFirst else -1) * 2.05 ** chessValue
                    if chessBelong == isFirst and whoNext != isFirst and \
                            ((eightY != 0 and self.board[position - 8] == (chessValue, not isFirst))
                             or (eightY != 24 and self.board[position + 8] == (chessValue, not isFirst))
                             or (x != 0 and self.board[position - 1] == (chessValue, not isFirst))
                             or (x != 7 and self.board[position + 1] == (chessValue, not isFirst))):  # 相同子相邻加成，增强种田力
                        valuePlus *= -1
                    value += valuePlus
        return value


# AI
class Player:
    class DecisionTreeNode:
        """
        决策树的节点类，存储有某个盘面以及与所有下一步可能情况的节点的链接
        """

        def __init__(self, board, depth, isFirst):
            """
            初始化方法
            :param board: 节点存储的盘面
            :param depth: 节点的深度，初始盘面为0，每一个操作(一轮4个)深度增加1
            :param isFirst: AI是否为先手，全局稳定变量
            """
            self.board = board
            self.depth = depth
            self.isFirst = isFirst
            # 分别从深度得到目前轮数、目前操作者和操作模式的信息
            self.currentRound = depth // 4
            self.currentPlayer = False if depth % 2 else True
            self.isCurrent = isFirst == self.currentPlayer  # 该节点下一步是否为AI执子
            self.mode = (depth % 4) // 2  # 该节点下一步操作类型，0为落子，1为移动
            self.children = dict()  # 所有子节点，键为一个operation
            # operation数据结构规约：(x,y)表示在该位置落子，0-3中的整数表示向上、下、左、右移动
            self.value = 0  # 该节点对应最优路径尾的盘面价值，在search后更新
            self.bestOperation = None  # 该节点对应最优路径的下一步最优操作

        def search(self, maxDepth, abLimit=None):
            """
            从该节点向下搜索到maxDepth深，回溯得到每一步的最优操作
            具体而言，回溯时遇到己方执子的节点将价值设为子节点中的最大价值；遇到对方执子的节点将价值设为子节点中的最小价值
            将己方执子的层称为极大层（取最大值），对方执子的层称为极小层（取最小值）
            :param maxDepth: 搜索到的最大深度，直到depth==maxDepth而不是搜索depth层
            :param abLimit: ab剪枝限制参数，见后
            :return: None
            """
            if self.depth == maxDepth:  # 搜索到最大层数，计算价值并回溯
                self.value = (self.board.evaluate(self.isFirst, self.depth % 4 != 3) if self.currentRound > 150 else \
                              self.board.evaluate1(self.isFirst, self.depth % 4 != 3)) if self.depth < 1964 else \
                              self.board.evaluate0(self.isFirst, self.depth % 4 != 3)
                return

            newAbLimit = None  # 初始化影响下一层AB剪枝的限制参数

            if self.mode == 0:  # 下一步为下棋
                for pos in self.board.getPosList(self.isFirst, self.currentPlayer, self.currentRound):  # 所有决定搜索的落子位置
                    if pos in self.children:  # 已经搜过，只需要更新价值而不需要重建节点
                        self.children[pos].search(maxDepth, newAbLimit)
                        newNode = self.children[pos]
                    else:
                        newBoard = self.board.copy()  # 用新棋盘模拟操作
                        newBoard.add(self.currentPlayer, pos)
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst)
                        newNode.search(maxDepth, newAbLimit)  # 新建节点并搜索
                        self.children[pos] = newNode

                    # alpha-beta剪枝模块，可以查阅网络上有关资料
                    # 具体而言，设节点a在极大层，其子节点b，c在极小层，b已经搜索完且价值为v_b
                    # 在搜索c的过程中，如果发现比v_b小的子节点，此时由于c在极小层必然会出现v_c<v_b
                    # 而a在极大层，所以v_c必然不会纳入考虑
                    # 这样，在此时便可以停止对c的搜索
                    # 在这里abLimit作为c的参数传入，代表着同层已搜索完节点的最大值（此处是v_b)
                    # 而newAbLimit在a层进行维护，在搜索子节点时传入，代表着下一层已搜索完节点的最大值
                    # 传入b时为None，说明还没有最大值产生；而搜完b时更新为v_b，将其传入c作为c的abLimit
                    # 反之同理
                    # 由于在比赛过程中每一次都使用原有的树向下延伸一层，可能被剪的枝在延展后会更优，所以重新搜索时仍然会重复考虑被剪的枝
                    # 实验表明这样做比每次重建树快

                    if newAbLimit is None:
                        newAbLimit = newNode.value
                        self.value = newAbLimit
                        self.bestOperation = pos
                    else:
                        # 极大层子节点中的最大值或极小层子节点中的最小值，同时维护newAbLimit和value
                        if (self.isCurrent and newNode.value > self.value) or (
                                not self.isCurrent and newNode.value < self.value):
                            self.value = newAbLimit = newNode.value
                            self.bestOperation = pos
                    # 极小层搜索到比abLimit的值小或极大层搜索到比abLimit的值大，停止对该节点的搜索，直接退回上一层
                    if abLimit is not None and ((self.isCurrent and newNode.value >= abLimit) or
                                                (not self.isCurrent and newNode.value <= abLimit)):
                        break

            else:  # 下一步为移动，ab剪枝策略同上
                for direction in ((3, 2, 1, 0) if self.currentPlayer else (2, 3, 0, 1)):
                    # 由于ab剪枝会在第二次遇到相同值时即不再搜索，因此会取第一个值
                    # 因此搜索顺序会影响策略，即启发式搜索
                    if direction in self.children:
                        self.children[direction].search(maxDepth, newAbLimit)
                        newNode = self.children[direction]
                    else:
                        newBoard = self.board.copy()
                        if not newBoard.move(self.currentPlayer, direction):
                            continue
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst)
                        newNode.search(maxDepth, newAbLimit)
                        self.children[direction] = newNode

                    if newAbLimit is None:
                        newAbLimit = newNode.value
                        self.value = newAbLimit
                        self.bestOperation = direction
                    else:
                        if (self.isCurrent and newNode.value > self.value) or \
                                (not self.isCurrent and newNode.value < self.value):
                            self.value = newAbLimit = newNode.value
                            self.bestOperation = direction
                    if abLimit is not None and ((self.isCurrent and newNode.value >= abLimit) or
                                                (not self.isCurrent and newNode.value <= abLimit)):
                        break
            if not self.children:  # 无步可走，子节点只有None操作
                newBoard = self.board.copy()
                newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst)
                newNode.search(maxDepth)
                self.children[None] = newNode
                self.value = newNode.value
                self.bestOperation = None

    class DecisionTree:
        """
        决策树，只负责存储根节点
        """

        def __init__(self, isFirst, array):
            """
            初始化方法
            :param isFirst: AI是否为先手，全局稳定变量
            :param array: 比赛开始生成的随机序列
            """
            nullBoard = MyChessboard(array)  # 用优化后的棋盘类生成的空棋盘
            self.array = array
            self.limitDepth = 4 * len(array)  # 尾盘时搜索深度溢出
            self.root = Player.DecisionTreeNode(nullBoard, 0, isFirst)  # 存储当前盘面对应的节点
            self.lastTime = 5

        def search(self, depth):
            """
            从根部开始搜索
            :param depth: 搜索层数，与节点search()方法的depth不同
            """
            self.root.search(min(self.root.depth + depth, self.limitDepth))

        def applyOperation(self, operation, currentBoard):
            """
            对方或己方进行一步操作后更改根节点
            :param operation:见上述规约
            :param currentBoard:当前盘面，用于新生成节点时初始化
            :return:
            """
            if operation in self.root.children:
                self.root = self.root.children[operation]
            else:  # 子节点中不存在该操作（一般为对方向己方落子），重新生成树
                self.root = Player.DecisionTreeNode(MyChessboard(self.array, currentBoard), self.root.depth + 1,
                                                    self.root.isFirst)

        def getbestOperation(self):  # 获取当前下一步的最优策略
            return self.root.bestOperation

        def BFSTree(self):
            """
            广度优先遍历树，返回字符串
            """
            res = [(None, self.root, 0, None)]
            currentLevel = 0
            ret = ""
            old_parent = None
            while res:
                action, cur, level, parent = res.pop(0)
                if level > currentLevel:
                    old_parent = parent
                    currentLevel = level
                    ret += '\n' + '\n'
                if old_parent != parent:
                    old_parent = parent
                    ret += '| '
                ret += '[' + str(action) + ', ' + str(cur.value // 0.01 / 100) + '\n' + str(cur.board) + '] '
                for child in cur.children:
                    res.append((child, cur.children[child], currentLevel + 1, cur))
            return ret + '\n'

    def __init__(self, isFirst, array):
        """
        初始化方法
        :param isFirst: AI是否为先手，全局稳定变量
        :param array: 比赛开始生成的随机序列
        """

        self.isFirst = isFirst
        self.array = array
        self.decisionTree = self.DecisionTree(self.isFirst, array)
        self.maxDepth = 6
        self.systemTime = 5
        self.sumEight = 0
        self.numEight = 0
        self.lastTime = 5
        self.decisionTree.search(self.maxDepth)

    def output(self, currentRound, board, mode):
        """
        :param currentRound: 当前轮数, 为从0开始的int
        :param board: 当前棋盘
        :param mode: mode = 'position' 对应位置模式,mode = '_position' 对应位置模式但无法落子,mode = 'direction' 对应方向模式,mode = '_direction' 对应方向模式但无法落子
        :return:
        """
        # 时间控制模块
        if self.isFirst:
            self.maxDepth = 6
        elif currentRound < 30:
            self.maxDepth = 5
        elif currentRound % 5 == 0:
            self.systemTime = board.getTime(self.isFirst)
            if self.maxDepth == 8:
                self.numEight += 1
                self.sumEight += self.lastTime - self.systemTime
            avgEight = self.sumEight / self.numEight if self.numEight else 0
            ratio = avgEight / ((self.systemTime - 0.1) * 5 / (500 - currentRound))
            if ratio < 0.87:
                self.maxDepth = 8
            else:
                self.maxDepth = 5
            # 防止超时
            if self.systemTime < 0.2:
                self.maxDepth = 5
            self.lastTime = self.systemTime

        if currentRound != 0 or mode != 'position' or not self.isFirst:
            # 更新对方操作
            lastOperation = board.getDecision(not self.isFirst)
            # 修改为operation的规约
            lastOperation = None if not lastOperation else (
                lastOperation[0] if len(lastOperation) == 1 else lastOperation)
            self.decisionTree.applyOperation(lastOperation, board)  # 更新策略树

        if mode[0] == '_':
            # 不可操作时不搜索树
            # 第一公理：某一步若继续搜索不会改变当前步策略，则停止搜索
            self.decisionTree.applyOperation(None, board)
            return None
        # 搜索最优策略
        if self.decisionTree.getbestOperation() is None or mode != 'position':
            # position模式用上次搜索的结果
            self.decisionTree.search(self.maxDepth)
        bestOperation = self.decisionTree.getbestOperation()  # 获取当前步操作并更新策略树
        self.decisionTree.applyOperation(bestOperation, board)
        return bestOperation


if __name__ == '__main__':
    num = int(input("输入随机数:"))
    array = [num for i in range(100)]
    
    print("输入盘面:")
    strb = input().split() + input().split() + input().split() + input().split()
    board = MyChessboard(array)
    for i in range(32):
        board.board[i] = (int(strb[i][1]) * 10 + int(strb[i][2]), (True if strb[i][0] == '+' else False))
    
    player = Player(input('输入先后手(True:先手,False:后手):') == 'True', array)
    player.decisionTree = player.DecisionTree(player.isFirst, array)
    player.decisionTree.root = player.DecisionTreeNode(board, int(input("输入初始深度(0:先手放置,1:后手放置,2:先手移动,3:后手移动):")), player.isFirst)
    player.decisionTree.search(int(input("输入搜索层数:")))
    print(player.decisionTree.BFSTree())
    print('AI选择:', player.decisionTree.getbestOperation())
